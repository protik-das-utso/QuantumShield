import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.assessment_engine.suitability import (
    HYBRID_PROFILES,
    USE_CASE_PROFILES,
    evaluate_application_suitability,
)
from app.core.security import get_current_user
from app.crypto_engine.pqc_adapter import get_pqc_library_capabilities
from app.database import get_db
from app.models import BenchmarkEvidenceModel, PqcAlgorithmModel, UserModel

router = APIRouter(prefix="/api", tags=["Algorithms, Suitability & Evidence"])


class EvidenceCreateRequest(BaseModel):
    source_title: str
    author_or_org: str
    publication_year: Optional[int] = None
    doi_or_url: Optional[str] = None
    table_or_section: Optional[str] = None
    algorithm: str
    parameter_set: Optional[str] = None
    cryptographic_function: str
    operation: str
    measurement_value: Optional[float] = None
    unit: str
    hardware: Optional[str] = None
    operating_system: Optional[str] = None
    library: Optional[str] = None
    software_version: Optional[str] = None
    methodology: Optional[str] = None
    evidence_quality: str = "Medium"
    verification_status: str = "User-Imported"
    notes: Optional[str] = None


@router.get("/algorithms")
def list_algorithms(function: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(PqcAlgorithmModel)
    if function:
        q = q.filter(PqcAlgorithmModel.cryptographic_function == function)
    rows = q.order_by(PqcAlgorithmModel.id.asc()).all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "family": a.family,
            "cryptographic_function": a.cryptographic_function,
            "is_post_quantum": a.is_post_quantum,
            "nist_security_category": a.nist_security_category,
            "classical_equivalent_bits": a.classical_equivalent_bits,
            "standardization_status": a.standardization_status,
            "standard_reference": a.standard_reference,
            "public_key_bytes": a.public_key_bytes,
            "private_key_bytes": a.private_key_bytes,
            "signature_or_ciphertext_bytes": a.signature_or_ciphertext_bytes,
            "security_assumption": a.security_assumption,
            "implementation_maturity": a.implementation_maturity,
            "local_library_supported": a.local_library_supported,
            "local_library_note": a.local_library_note,
            "notes": a.notes,
        }
        for a in rows
    ]


@router.get("/algorithms/compare")
def compare_algorithms(function: str = "digital_signature", db: Session = Depends(get_db)):
    """
    Compare algorithms strictly within the same cryptographic function.
    Never compares signing time against KEM encapsulation time as equivalent operations.
    """
    if function not in {"digital_signature", "key_establishment"}:
        raise HTTPException(status_code=400, detail="function must be 'digital_signature' or 'key_establishment'")

    algs = db.query(PqcAlgorithmModel).filter(PqcAlgorithmModel.cryptographic_function == function).all()
    ev = (
        db.query(BenchmarkEvidenceModel)
        .filter(
            BenchmarkEvidenceModel.cryptographic_function == function,
            BenchmarkEvidenceModel.verification_status == "Verified",
        )
        .all()
    )

    ev_by_alg: dict[str, list[dict]] = {}
    distinct_envs = set()
    for row in ev:
        if row.hardware or row.library:
            distinct_envs.add(f"{row.hardware or 'Unknown HW'} / {row.library or 'Unknown Lib'}")
        ev_by_alg.setdefault(row.algorithm, []).append({
            "operation": row.operation,
            "value": row.measurement_value,
            "unit": row.unit,
            "hardware": row.hardware,
            "library": row.library,
            "source": row.source_title,
            "verification_status": row.verification_status,
        })

    return {
        "cryptographic_function": function,
        "head_to_head_disclosure": (
            "Cross-source benchmark records use different hardware, libraries, or methodologies and are "
            "NOT controlled head-to-head benchmarks unless they share identical environment metadata."
            if len(distinct_envs) > 1
            else "All verified records in this view share the same documented test environment."
        ),
        "algorithms": [
            {
                "id": a.id,
                "name": a.name,
                "family": a.family,
                "is_post_quantum": a.is_post_quantum,
                "nist_security_category": a.nist_security_category,
                "public_key_bytes": a.public_key_bytes,
                "private_key_bytes": a.private_key_bytes,
                "signature_or_ciphertext_bytes": a.signature_or_ciphertext_bytes,
                "security_assumption": a.security_assumption,
                "standardization_status": a.standardization_status,
                "implementation_maturity": a.implementation_maturity,
                "local_library_supported": a.local_library_supported,
                "verified_benchmarks": ev_by_alg.get(a.name, []),
            }
            for a in algs
        ],
        "local_capabilities": get_pqc_library_capabilities(),
    }


@router.get("/algorithms/{alg_id}")
def get_algorithm(alg_id: int, db: Session = Depends(get_db)):
    a = db.query(PqcAlgorithmModel).filter(PqcAlgorithmModel.id == alg_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Algorithm not found")
    return {
        "id": a.id,
        "name": a.name,
        "family": a.family,
        "cryptographic_function": a.cryptographic_function,
        "is_post_quantum": a.is_post_quantum,
        "nist_security_category": a.nist_security_category,
        "standardization_status": a.standardization_status,
        "standard_reference": a.standard_reference,
        "public_key_bytes": a.public_key_bytes,
        "private_key_bytes": a.private_key_bytes,
        "signature_or_ciphertext_bytes": a.signature_or_ciphertext_bytes,
        "security_assumption": a.security_assumption,
        "implementation_maturity": a.implementation_maturity,
        "local_library_supported": a.local_library_supported,
        "local_library_note": a.local_library_note,
        "notes": a.notes,
    }


@router.get("/suitability")
def get_suitability_matrix(use_case: Optional[str] = None, target_algorithm: Optional[str] = None):
    if use_case and target_algorithm:
        return evaluate_application_suitability(use_case, target_algorithm)
    return {
        "use_cases": USE_CASE_PROFILES,
    }


@router.get("/hybrid")
def get_hybrid_assessment():
    return {
        "profiles": HYBRID_PROFILES,
        "note": (
            "Hybrid Key Establishment, Dual Signatures, Composite Signatures, and Multiple Certificates are distinct "
            "mechanisms and are NOT interchangeable. Standardization status varies by IETF profile."
        ),
    }


@router.get("/evidence")
def list_evidence(
    verification_status: Optional[str] = None,
    cryptographic_function: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(BenchmarkEvidenceModel)
    if verification_status:
        q = q.filter(BenchmarkEvidenceModel.verification_status == verification_status)
    if cryptographic_function:
        q = q.filter(BenchmarkEvidenceModel.cryptographic_function == cryptographic_function)
    rows = q.order_by(BenchmarkEvidenceModel.id.asc()).all()
    return [
        {
            "id": e.id,
            "source_title": e.source_title,
            "author_or_org": e.author_or_org,
            "publication_year": e.publication_year,
            "doi_or_url": e.doi_or_url,
            "table_or_section": e.table_or_section,
            "algorithm": e.algorithm,
            "parameter_set": e.parameter_set,
            "cryptographic_function": e.cryptographic_function,
            "operation": e.operation,
            "measurement_value": e.measurement_value,
            "unit": e.unit,
            "hardware": e.hardware,
            "operating_system": e.operating_system,
            "library": e.library,
            "software_version": e.software_version,
            "methodology": e.methodology,
            "evidence_quality": e.evidence_quality,
            "verification_status": e.verification_status,
            "notes": e.notes,
        }
        for e in rows
    ]


@router.post("/evidence")
def create_evidence(
    req: EvidenceCreateRequest,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    record = BenchmarkEvidenceModel(**req.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"id": record.id, **req.model_dump()}


@router.get("/evidence/{evidence_id}")
def get_evidence(evidence_id: int, db: Session = Depends(get_db)):
    e = db.query(BenchmarkEvidenceModel).filter(BenchmarkEvidenceModel.id == evidence_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Evidence record not found")
    return {
        "id": e.id,
        "source_title": e.source_title,
        "author_or_org": e.author_or_org,
        "publication_year": e.publication_year,
        "doi_or_url": e.doi_or_url,
        "table_or_section": e.table_or_section,
        "algorithm": e.algorithm,
        "parameter_set": e.parameter_set,
        "cryptographic_function": e.cryptographic_function,
        "operation": e.operation,
        "measurement_value": e.measurement_value,
        "unit": e.unit,
        "hardware": e.hardware,
        "operating_system": e.operating_system,
        "library": e.library,
        "software_version": e.software_version,
        "methodology": e.methodology,
        "evidence_quality": e.evidence_quality,
        "verification_status": e.verification_status,
        "notes": e.notes,
    }
