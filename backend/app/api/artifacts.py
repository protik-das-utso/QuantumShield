import hashlib
import ipaddress
import json
import re
import socket
import ssl
import uuid
from pathlib import Path
from typing import Optional

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import ALLOWED_ARTIFACT_EXTENSIONS, MAX_UPLOAD_SIZE_BYTES, SAMPLE_CERTS_DIR, UPLOADS_DIR
from app.core.security import (
    check_rate_limit,
    contains_private_key_material,
    ensure_safe_path,
    get_current_user,
    sanitize_filename,
)
from app.crypto_engine.chain_analyzer import analyze_certificate_chain
from app.crypto_engine.detector import detect_algorithms_from_parsed
from app.crypto_engine.parser import parse_pki_artifact
from app.database import get_db
from app.models import (
    AuditLogModel,
    CertificateChainModel,
    CertificateModel,
    DetectedAlgorithmModel,
    TrustAnchorModel,
    UploadedArtifactModel,
    UserModel,
)

router = APIRouter(prefix="/api", tags=["Artifacts & Certificates"])


def _ingest_artifact_bytes(
    content: bytes,
    safe_orig: str,
    ext: str,
    db: Session,
    current_user: UserModel,
    request: Request,
    action_label: str = "ARTIFACT_UPLOADED",
    extra_meta: Optional[dict] = None,
) -> dict:
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size ({MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB)",
        )

    # Security rule: never accept or store private keys
    if contains_private_key_material(content):
        raise HTTPException(
            status_code=400,
            detail=(
                "Private key material detected and rejected. QuantumShield does not accept or store "
                "private cryptographic keys. Please upload only X.509 certificates, public keys, chains, or CSRs."
            ),
        )

    sha256_hash = hashlib.sha256(content).hexdigest()
    stored_name = f"{uuid.uuid4().hex}_{safe_orig}"
    storage_path = ensure_safe_path(UPLOADS_DIR, stored_name)
    storage_path.write_bytes(content)

    try:
        parsed = parse_pki_artifact(content, safe_orig)
        if extra_meta:
            parsed.setdefault("summary", {}).update(extra_meta)
    except ValueError as exc:
        artifact = UploadedArtifactModel(
            owner_id=current_user.id,
            original_filename=safe_orig,
            stored_filename=stored_name,
            storage_path=str(storage_path),
            artifact_type="unparsed",
            file_extension=ext,
            file_size_bytes=len(content),
            sha256_hash=sha256_hash,
            parse_status="ERROR",
            parse_error=str(exc),
        )
        db.add(artifact)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))

    artifact = UploadedArtifactModel(
        owner_id=current_user.id,
        original_filename=safe_orig,
        stored_filename=stored_name,
        storage_path=str(storage_path),
        artifact_type=parsed["artifact_type"],
        file_extension=ext,
        file_size_bytes=len(content),
        sha256_hash=sha256_hash,
        parse_status="PARSED",
        parsed_summary_json=json.dumps(parsed, default=str),
    )
    db.add(artifact)
    db.commit()
    db.refresh(artifact)

    # Chain analysis if certificates present
    chain_record: Optional[CertificateChainModel] = None
    certs_list = parsed.get("certificates", [])
    if certs_list:
        anchors = [
            {
                "name": a.name,
                "subject_dn": a.subject_dn,
                "fingerprint_sha256": a.fingerprint_sha256,
                "certificate_pem": a.certificate_pem,
                "is_enabled": a.is_enabled,
            }
            for a in db.query(TrustAnchorModel).filter(TrustAnchorModel.is_enabled == True).all()
        ]
        chain_res = analyze_certificate_chain(certs_list, anchors)
        chain_record = CertificateChainModel(
            artifact_id=artifact.id,
            chain_name=f"Chain for {safe_orig}",
            chain_depth=chain_res["chain_depth"],
            total_chain_size_bytes=chain_res["total_chain_size_bytes"],
            has_root=chain_res["has_root"],
            has_intermediate=chain_res["has_intermediate"],
            has_leaf=chain_res["has_leaf"],
            missing_intermediate=chain_res["missing_intermediate"],
            is_ordered=chain_res["is_ordered"],
            path_validation_status=chain_res["path_validation_status"],
            revocation_checked=False,
            revocation_note=chain_res["revocation_note"],
            chain_notes_json=json.dumps(chain_res["notes"]),
        )
        db.add(chain_record)
        db.commit()
        db.refresh(chain_record)

        for c in chain_res["ordered_certs"]:
            cert_model = CertificateModel(
                artifact_id=artifact.id,
                chain_id=chain_record.id,
                owner_id=current_user.id,
                serial_number=c["serial_number"],
                common_name=c["common_name"],
                subject_dn=c["subject_dn"],
                issuer_dn=c["issuer_dn"],
                certificate_pem=c["certificate_pem"],
                valid_from=c["valid_from"],
                valid_to=c["valid_to"],
                cert_size_bytes=c["cert_size_bytes"],
                fingerprint_sha256=c["fingerprint_sha256"],
                version=c["version"],
                signature_algorithm=c["signature_algorithm"],
                public_key_algorithm=c["public_key_algorithm"],
                public_key_size=c["public_key_size"],
                curve_name=c["curve_name"],
                san_json=json.dumps(c["san_list"]),
                key_usage_json=json.dumps(c["key_usage"]),
                ext_key_usage_json=json.dumps(c["ext_key_usage"]),
                basic_constraints_json=json.dumps(c["basic_constraints"]),
                extensions_json=json.dumps(c["extensions"]),
                is_ca=c["is_ca"],
                is_self_signed=c["is_self_signed"],
                chain_position=c.get("chain_position"),
            )
            db.add(cert_model)
        db.commit()

    # Detect algorithms
    detected = detect_algorithms_from_parsed(parsed)
    for d in detected:
        db.add(DetectedAlgorithmModel(
            artifact_id=artifact.id,
            algorithm_name=d["algorithm_name"],
            cryptographic_function=d["cryptographic_function"],
            parameter_set=d["parameter_set"],
            key_size=d["key_size"],
            security_classification=d["security_classification"],
            standardization_status=d["standardization_status"],
            quantum_vulnerability=d["quantum_vulnerability"],
            identification_source=d["identification_source"],
            detection_confidence=d["detection_confidence"],
        ))
    db.add(AuditLogModel(
        user_id=current_user.id,
        username=current_user.username,
        action=action_label,
        resource_type="artifact",
        resource_id=str(artifact.id),
        details=f"Processed {safe_orig} ({parsed['artifact_type']})",
        ip_address=request.client.host if request.client else None,
    ))
    db.commit()

    return _artifact_detail(artifact, db)


@router.post("/artifacts/upload")
async def upload_pki_artifact(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    check_rate_limit(request)

    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    safe_orig = sanitize_filename(file.filename)
    ext = Path(safe_orig).suffix.lower()
    if ext not in ALLOWED_ARTIFACT_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_ARTIFACT_EXTENSIONS))}",
        )

    content = await file.read()
    return _ingest_artifact_bytes(content, safe_orig, ext, db, current_user, request)


class DomainScanRequest(BaseModel):
    hostname: str = Field(..., min_length=3, max_length=253)
    port: int = Field(443, ge=1, le=65535)


@router.get("/artifacts/samples")
def list_sample_artifacts():
    samples = [
        {"filename": "valid_rsa_2048.pem", "label": "Valid RSA-2048 TLS Certificate", "description": "Standard RSA-2048 X.509 certificate (quantum-vulnerable classical baseline)."},
        {"filename": "valid_ecdsa_p256.pem", "label": "Valid ECDSA P-256 Certificate", "description": "Elliptic Curve P-256 X.509 certificate (quantum-vulnerable classical baseline)."},
        {"filename": "expired_rsa_2048.pem", "label": "Expired RSA-2048 Certificate", "description": "Expired certificate demonstrating Critical validity risk detection."},
        {"filename": "three_tier_chain.pem", "label": "3-Tier PKI Certificate Chain", "description": "Complete Leaf -> Intermediate -> Root CA chain for chain explorer testing."},
    ]
    return [s for s in samples if (SAMPLE_CERTS_DIR / s["filename"]).exists()]


@router.post("/artifacts/analyze-sample/{sample_name}")
def analyze_sample_artifact(
    sample_name: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    check_rate_limit(request)
    safe_name = sanitize_filename(sample_name)
    sample_path = ensure_safe_path(SAMPLE_CERTS_DIR, safe_name)
    if not sample_path.exists():
        raise HTTPException(status_code=404, detail="Sample certificate not found")
    return _ingest_artifact_bytes(
        sample_path.read_bytes(),
        safe_name,
        sample_path.suffix.lower(),
        db,
        current_user,
        request,
        action_label="SAMPLE_ANALYZED",
    )


@router.post("/artifacts/scan-domain")
def scan_live_domain_certificate(
    req: DomainScanRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    check_rate_limit(request)
    host = req.hostname.strip().lower()
    host = re.sub(r"^https?://", "", host).split("/")[0].split(":")[0]
    if not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", host):
        raise HTTPException(status_code=400, detail="Please enter a valid public domain name (e.g. github.com)")

    try:
        addr_info = socket.getaddrinfo(host, req.port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise HTTPException(status_code=400, detail=f"DNS resolution failed for '{host}': {exc}")

    # SSRF Protection: block private, loopback, link-local, or reserved IPs
    for info in addr_info:
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if not ip_obj.is_global:
            raise HTTPException(status_code=400, detail="Scanning private or local network addresses is not permitted.")

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    try:
        with socket.create_connection((host, req.port), timeout=6) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                der_cert = ssock.getpeercert(binary_form=True)
                cipher_info = ssock.cipher()
                tls_ver = ssock.version()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TLS connection to {host}:{req.port} failed: {exc}")

    if not der_cert:
        raise HTTPException(status_code=502, detail=f"No peer certificate returned by {host}:{req.port}")

    cert_obj = x509.load_der_x509_certificate(der_cert)
    pem_bytes = cert_obj.public_bytes(serialization.Encoding.PEM)

    return _ingest_artifact_bytes(
        pem_bytes,
        f"{host}_live_tls.pem",
        ".pem",
        db,
        current_user,
        request,
        action_label="LIVE_DOMAIN_SCANNED",
        extra_meta={
            "scanned_domain": f"{host}:{req.port}",
            "tls_version": tls_ver,
            "negotiated_cipher": cipher_info[0] if cipher_info else None,
        },
    )


def _artifact_detail(a: UploadedArtifactModel, db: Session) -> dict:
    certs = db.query(CertificateModel).filter(CertificateModel.artifact_id == a.id).all()
    chains = db.query(CertificateChainModel).filter(CertificateChainModel.artifact_id == a.id).all()
    algs = db.query(DetectedAlgorithmModel).filter(DetectedAlgorithmModel.artifact_id == a.id).all()
    return {
        "id": a.id,
        "owner_id": a.owner_id,
        "original_filename": a.original_filename,
        "artifact_type": a.artifact_type,
        "file_extension": a.file_extension,
        "file_size_bytes": a.file_size_bytes,
        "sha256_hash": a.sha256_hash,
        "parse_status": a.parse_status,
        "parse_error": a.parse_error,
        "parsed_summary": json.loads(a.parsed_summary_json) if a.parsed_summary_json else {},
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "certificates": [
            {
                "id": c.id,
                "common_name": c.common_name,
                "subject_dn": c.subject_dn,
                "issuer_dn": c.issuer_dn,
                "serial_number": c.serial_number,
                "signature_algorithm": c.signature_algorithm,
                "public_key_algorithm": c.public_key_algorithm,
                "public_key_size": c.public_key_size,
                "curve_name": c.curve_name,
                "valid_from": c.valid_from.isoformat(),
                "valid_to": c.valid_to.isoformat(),
                "cert_size_bytes": c.cert_size_bytes,
                "fingerprint_sha256": c.fingerprint_sha256,
                "version": c.version,
                "is_ca": c.is_ca,
                "is_self_signed": c.is_self_signed,
                "chain_position": c.chain_position,
                "san_list": json.loads(c.san_json) if c.san_json else [],
                "key_usage": json.loads(c.key_usage_json) if c.key_usage_json else {},
                "ext_key_usage": json.loads(c.ext_key_usage_json) if c.ext_key_usage_json else [],
                "basic_constraints": json.loads(c.basic_constraints_json) if c.basic_constraints_json else {},
                "extensions": json.loads(c.extensions_json) if c.extensions_json else [],
            }
            for c in certs
        ],
        "chain": (
            {
                "id": chains[0].id,
                "chain_depth": chains[0].chain_depth,
                "total_chain_size_bytes": chains[0].total_chain_size_bytes,
                "has_root": chains[0].has_root,
                "has_intermediate": chains[0].has_intermediate,
                "has_leaf": chains[0].has_leaf,
                "missing_intermediate": chains[0].missing_intermediate,
                "is_ordered": chains[0].is_ordered,
                "path_validation_status": chains[0].path_validation_status,
                "revocation_checked": chains[0].revocation_checked,
                "revocation_note": chains[0].revocation_note,
                "notes": json.loads(chains[0].chain_notes_json) if chains[0].chain_notes_json else [],
            }
            if chains
            else None
        ),
        "detected_algorithms": [
            {
                "id": alg.id,
                "algorithm_name": alg.algorithm_name,
                "cryptographic_function": alg.cryptographic_function,
                "parameter_set": alg.parameter_set,
                "key_size": alg.key_size,
                "security_classification": alg.security_classification,
                "standardization_status": alg.standardization_status,
                "quantum_vulnerability": alg.quantum_vulnerability,
                "identification_source": alg.identification_source,
                "detection_confidence": alg.detection_confidence,
            }
            for alg in algs
        ],
    }


@router.get("/artifacts")
def list_artifacts(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    q = db.query(UploadedArtifactModel)
    if current_user.role and current_user.role.name == "Standard User":
        q = q.filter(UploadedArtifactModel.owner_id == current_user.id)
    items = q.order_by(UploadedArtifactModel.id.desc()).all()
    return [
        {
            "id": a.id,
            "original_filename": a.original_filename,
            "artifact_type": a.artifact_type,
            "file_size_bytes": a.file_size_bytes,
            "sha256_hash": a.sha256_hash,
            "parse_status": a.parse_status,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in items
    ]


@router.get("/artifacts/{artifact_id}")
def get_artifact(
    artifact_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    a = db.query(UploadedArtifactModel).filter(UploadedArtifactModel.id == artifact_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if current_user.role and current_user.role.name == "Standard User" and a.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to this artifact")
    return _artifact_detail(a, db)


@router.delete("/artifacts/{artifact_id}")
def delete_artifact(
    artifact_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    a = db.query(UploadedArtifactModel).filter(UploadedArtifactModel.id == artifact_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if current_user.role and current_user.role.name == "Standard User" and a.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    try:
        Path(a.storage_path).unlink(missing_ok=True)
    except Exception:
        pass
    db.delete(a)
    db.commit()
    return {"status": "deleted", "id": artifact_id}


@router.get("/certificates/{cert_id}")
def get_certificate_detail(
    cert_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    c = db.query(CertificateModel).filter(CertificateModel.id == cert_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Certificate not found")
    if current_user.role and current_user.role.name == "Standard User" and c.owner_id not in (None, current_user.id):
        raise HTTPException(status_code=403, detail="Access denied")
    return {
        "id": c.id,
        "artifact_id": c.artifact_id,
        "chain_id": c.chain_id,
        "common_name": c.common_name,
        "subject_dn": c.subject_dn,
        "issuer_dn": c.issuer_dn,
        "serial_number": c.serial_number,
        "version": c.version,
        "signature_algorithm": c.signature_algorithm,
        "public_key_algorithm": c.public_key_algorithm,
        "public_key_size": c.public_key_size,
        "curve_name": c.curve_name,
        "valid_from": c.valid_from.isoformat(),
        "valid_to": c.valid_to.isoformat(),
        "cert_size_bytes": c.cert_size_bytes,
        "fingerprint_sha256": c.fingerprint_sha256,
        "is_ca": c.is_ca,
        "is_self_signed": c.is_self_signed,
        "chain_position": c.chain_position,
        "certificate_pem": c.certificate_pem,
        "san_list": json.loads(c.san_json) if c.san_json else [],
        "key_usage": json.loads(c.key_usage_json) if c.key_usage_json else {},
        "ext_key_usage": json.loads(c.ext_key_usage_json) if c.ext_key_usage_json else [],
        "basic_constraints": json.loads(c.basic_constraints_json) if c.basic_constraints_json else {},
        "extensions": json.loads(c.extensions_json) if c.extensions_json else [],
    }


@router.get("/certificates/{cert_id}/chain")
def get_certificate_chain(
    cert_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    c = db.query(CertificateModel).filter(CertificateModel.id == cert_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Certificate not found")
    if not c.chain_id:
        return {"chain": None, "certificates": [get_certificate_detail(cert_id, db, current_user)]}
    chain = db.query(CertificateChainModel).filter(CertificateChainModel.id == c.chain_id).first()
    chain_certs = db.query(CertificateModel).filter(CertificateModel.chain_id == c.chain_id).all()
    return {
        "chain": {
            "id": chain.id,
            "chain_name": chain.chain_name,
            "chain_depth": chain.chain_depth,
            "total_chain_size_bytes": chain.total_chain_size_bytes,
            "has_root": chain.has_root,
            "has_intermediate": chain.has_intermediate,
            "has_leaf": chain.has_leaf,
            "missing_intermediate": chain.missing_intermediate,
            "is_ordered": chain.is_ordered,
            "path_validation_status": chain.path_validation_status,
            "revocation_checked": chain.revocation_checked,
            "revocation_note": chain.revocation_note,
            "notes": json.loads(chain.chain_notes_json) if chain.chain_notes_json else [],
        } if chain else None,
        "certificates": [
            {
                "id": cc.id,
                "common_name": cc.common_name,
                "subject_dn": cc.subject_dn,
                "issuer_dn": cc.issuer_dn,
                "public_key_algorithm": cc.public_key_algorithm,
                "signature_algorithm": cc.signature_algorithm,
                "cert_size_bytes": cc.cert_size_bytes,
                "chain_position": cc.chain_position,
                "valid_to": cc.valid_to.isoformat(),
                "is_ca": cc.is_ca,
            }
            for cc in chain_certs
        ],
    }
