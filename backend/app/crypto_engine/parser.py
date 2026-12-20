import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import (
    dh, dsa, ec, ed448, ed25519, mldsa, rsa, x448, x25519
)
from cryptography.x509.oid import ExtensionOID

PEM_CERT_PATTERN = re.compile(
    rb"-----BEGIN CERTIFICATE-----\s+.*?\s+-----END CERTIFICATE-----",
    re.DOTALL,
)
PEM_CSR_PATTERN = re.compile(
    rb"-----BEGIN (?:NEW )?CERTIFICATE REQUEST-----\s+.*?\s+-----END (?:NEW )?CERTIFICATE REQUEST-----",
    re.DOTALL,
)


def _extract_public_key_info(pub_key: Any) -> Dict[str, Any]:
    if isinstance(pub_key, rsa.RSAPublicKey):
        return {
            "algorithm": f"RSA-{pub_key.key_size}",
            "family": "RSA",
            "key_size": pub_key.key_size,
            "curve_name": None,
            "function": "digital_signature_or_key_establishment",
        }
    if isinstance(pub_key, ec.EllipticCurvePublicKey):
        curve = pub_key.curve.name
        return {
            "algorithm": f"ECDSA {curve.upper()}" if "secp" not in curve.lower() else f"ECDSA ({curve})",
            "family": "ECC",
            "key_size": pub_key.key_size,
            "curve_name": curve,
            "function": "digital_signature_or_key_agreement",
        }
    if isinstance(pub_key, ed25519.Ed25519PublicKey):
        return {"algorithm": "Ed25519", "family": "EdDSA", "key_size": 256, "curve_name": "Ed25519", "function": "digital_signature"}
    if isinstance(pub_key, ed448.Ed448PublicKey):
        return {"algorithm": "Ed448", "family": "EdDSA", "key_size": 448, "curve_name": "Ed448", "function": "digital_signature"}
    if isinstance(pub_key, x25519.X25519PublicKey):
        return {"algorithm": "X25519", "family": "ECDH", "key_size": 256, "curve_name": "X25519", "function": "key_establishment"}
    if isinstance(pub_key, x448.X448PublicKey):
        return {"algorithm": "X448", "family": "ECDH", "key_size": 448, "curve_name": "X448", "function": "key_establishment"}
    if isinstance(pub_key, dh.DHPublicKey):
        return {"algorithm": f"DH-{pub_key.key_size}", "family": "DH", "key_size": pub_key.key_size, "curve_name": None, "function": "key_establishment"}
    if isinstance(pub_key, dsa.DSAPublicKey):
        return {"algorithm": f"DSA-{pub_key.key_size}", "family": "DSA", "key_size": pub_key.key_size, "curve_name": None, "function": "digital_signature"}
    if isinstance(pub_key, mldsa.MLDSA44PublicKey):
        return {"algorithm": "ML-DSA-44", "family": "ML-DSA", "key_size": 1312 * 8, "curve_name": None, "function": "digital_signature"}
    if isinstance(pub_key, mldsa.MLDSA65PublicKey):
        return {"algorithm": "ML-DSA-65", "family": "ML-DSA", "key_size": 1952 * 8, "curve_name": None, "function": "digital_signature"}
    if isinstance(pub_key, mldsa.MLDSA87PublicKey):
        return {"algorithm": "ML-DSA-87", "family": "ML-DSA", "key_size": 2592 * 8, "curve_name": None, "function": "digital_signature"}

    return {
        "algorithm": "Unknown or unsupported algorithm.",
        "family": "Unknown",
        "key_size": None,
        "curve_name": None,
        "function": "unknown",
    }


def _safe_cn(name: x509.Name) -> str:
    attrs = name.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
    if attrs:
        return str(attrs[0].value)
    return name.rfc4514_string() or "Unnamed Subject"


def _extract_cert_details(cert: x509.Certificate, raw_bytes: bytes) -> Dict[str, Any]:
    pub_info = _extract_public_key_info(cert.public_key())

    sig_alg_name = "Unknown"
    try:
        sig_alg_name = cert.signature_algorithm_oid._name or cert.signature_algorithm_oid.dotted_string
    except Exception:
        try:
            sig_alg_name = cert.signature_algorithm_oid.dotted_string
        except Exception:
            pass

    san_list: List[str] = []
    try:
        san_ext = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME).value
        san_list = [str(v.value) for v in san_ext]
    except x509.ExtensionNotFound:
        pass
    except Exception:
        pass

    key_usage: Dict[str, bool] = {}
    try:
        ku = cert.extensions.get_extension_for_oid(ExtensionOID.KEY_USAGE).value
        key_usage = {
            "digital_signature": ku.digital_signature,
            "content_commitment": ku.content_commitment,
            "key_encipherment": ku.key_encipherment,
            "data_encipherment": ku.data_encipherment,
            "key_agreement": ku.key_agreement,
            "key_cert_sign": ku.key_cert_sign,
            "crl_sign": ku.crl_sign,
        }
    except x509.ExtensionNotFound:
        pass
    except Exception:
        pass

    ext_key_usage: List[str] = []
    try:
        eku = cert.extensions.get_extension_for_oid(ExtensionOID.EXTENDED_KEY_USAGE).value
        ext_key_usage = [oid._name or oid.dotted_string for oid in eku]
    except x509.ExtensionNotFound:
        pass
    except Exception:
        pass

    basic_constraints: Dict[str, Any] = {"ca": False, "path_length": None}
    try:
        bc = cert.extensions.get_extension_for_oid(ExtensionOID.BASIC_CONSTRAINTS).value
        basic_constraints = {"ca": bc.ca, "path_length": bc.path_length}
    except x509.ExtensionNotFound:
        pass
    except Exception:
        pass

    extensions_summary = []
    for ext in cert.extensions:
        extensions_summary.append({
            "oid": ext.oid.dotted_string,
            "name": getattr(ext.oid, "_name", ext.oid.dotted_string),
            "critical": ext.critical,
        })

    pem_bytes = cert.public_bytes(serialization.Encoding.PEM)
    der_bytes = cert.public_bytes(serialization.Encoding.DER)
    fp_sha256 = hashlib.sha256(der_bytes).hexdigest()

    valid_from = cert.not_valid_before_utc
    valid_to = cert.not_valid_after_utc
    subject_dn = cert.subject.rfc4514_string()
    issuer_dn = cert.issuer.rfc4514_string()

    return {
        "serial_number": format(cert.serial_number, "x"),
        "common_name": _safe_cn(cert.subject),
        "subject_dn": subject_dn,
        "issuer_dn": issuer_dn,
        "certificate_pem": pem_bytes.decode("utf-8"),
        "valid_from": valid_from,
        "valid_to": valid_to,
        "is_expired": valid_to < datetime.now(timezone.utc),
        "cert_size_bytes": len(der_bytes),
        "fingerprint_sha256": fp_sha256,
        "version": cert.version.name,
        "signature_algorithm": sig_alg_name,
        "signature_algorithm_oid": cert.signature_algorithm_oid.dotted_string,
        "public_key_algorithm": pub_info["algorithm"],
        "public_key_family": pub_info["family"],
        "public_key_size": pub_info["key_size"],
        "curve_name": pub_info["curve_name"],
        "san_list": san_list,
        "key_usage": key_usage,
        "ext_key_usage": ext_key_usage,
        "basic_constraints": basic_constraints,
        "extensions": extensions_summary,
        "is_ca": bool(basic_constraints.get("ca", False)),
        "is_self_signed": subject_dn == issuer_dn,
    }


def parse_pki_artifact(content: bytes, filename: str) -> Dict[str, Any]:
    """
    Parse an uploaded PKI artifact (.pem, .crt, .cer, .der, .pub, .csr).
    Strictly performs parsing and metadata extraction; does not claim full path validation.
    """
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    pem_certs = PEM_CERT_PATTERN.findall(content)

    # 1. PEM Certificate or Certificate Chain
    if pem_certs:
        parsed_certs = []
        for idx, cert_pem in enumerate(pem_certs):
            cert = x509.load_pem_x509_certificate(cert_pem)
            parsed_certs.append(_extract_cert_details(cert, cert_pem))
        artifact_type = "certificate_chain" if len(parsed_certs) > 1 else "x509_certificate"
        return {
            "artifact_type": artifact_type,
            "certificates": parsed_certs,
            "public_key": None,
            "csr": None,
            "summary": {
                "certificate_count": len(parsed_certs),
                "primary_subject": parsed_certs[0]["common_name"],
                "parsing_only_note": "Parsing extracted X.509 fields; full trust-anchor path validation requires chain analysis.",
            },
        }

    # 2. PEM CSR
    if PEM_CSR_PATTERN.search(content):
        csr = x509.load_pem_x509_csr(content)
        pub_info = _extract_public_key_info(csr.public_key())
        sig_alg = getattr(csr.signature_algorithm_oid, "_name", csr.signature_algorithm_oid.dotted_string)
        return {
            "artifact_type": "csr",
            "certificates": [],
            "public_key": pub_info,
            "csr": {
                "subject_dn": csr.subject.rfc4514_string(),
                "common_name": _safe_cn(csr.subject),
                "signature_algorithm": sig_alg,
                "is_signature_valid": csr.is_signature_valid,
                "public_key_algorithm": pub_info["algorithm"],
                "public_key_size": pub_info["key_size"],
                "curve_name": pub_info["curve_name"],
            },
            "summary": {
                "subject": _safe_cn(csr.subject),
                "signature_algorithm": sig_alg,
            },
        }

    # 3. PEM Public Key
    if b"BEGIN PUBLIC KEY" in content or b"BEGIN RSA PUBLIC KEY" in content:
        pub_key = serialization.load_pem_public_key(content)
        pub_info = _extract_public_key_info(pub_key)
        der_pub = pub_key.public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return {
            "artifact_type": "public_key",
            "certificates": [],
            "public_key": {
                **pub_info,
                "fingerprint_sha256": hashlib.sha256(der_pub).hexdigest(),
                "spki_size_bytes": len(der_pub),
            },
            "csr": None,
            "summary": {
                "algorithm": pub_info["algorithm"],
                "key_size": pub_info["key_size"],
            },
        }

    # 4. DER binary formats (.der, .cer, .crt, .pub, .csr)
    if ext in {".der", ".cer", ".crt"}:
        cert = x509.load_der_x509_certificate(content)
        details = _extract_cert_details(cert, content)
        return {
            "artifact_type": "x509_certificate",
            "certificates": [details],
            "public_key": None,
            "csr": None,
            "summary": {
                "certificate_count": 1,
                "primary_subject": details["common_name"],
            },
        }

    if ext == ".csr":
        csr = x509.load_der_x509_csr(content)
        pub_info = _extract_public_key_info(csr.public_key())
        sig_alg = getattr(csr.signature_algorithm_oid, "_name", csr.signature_algorithm_oid.dotted_string)
        return {
            "artifact_type": "csr",
            "certificates": [],
            "public_key": pub_info,
            "csr": {
                "subject_dn": csr.subject.rfc4514_string(),
                "common_name": _safe_cn(csr.subject),
                "signature_algorithm": sig_alg,
                "is_signature_valid": csr.is_signature_valid,
                "public_key_algorithm": pub_info["algorithm"],
                "public_key_size": pub_info["key_size"],
                "curve_name": pub_info["curve_name"],
            },
            "summary": {"subject": _safe_cn(csr.subject), "signature_algorithm": sig_alg},
        }

    if ext == ".pub":
        pub_key = serialization.load_der_public_key(content)
        pub_info = _extract_public_key_info(pub_key)
        return {
            "artifact_type": "public_key",
            "certificates": [],
            "public_key": {
                **pub_info,
                "fingerprint_sha256": hashlib.sha256(content).hexdigest(),
                "spki_size_bytes": len(content),
            },
            "csr": None,
            "summary": {"algorithm": pub_info["algorithm"], "key_size": pub_info["key_size"]},
        }

    # Final fallback: try DER X.509 then DER Public Key
    try:
        cert = x509.load_der_x509_certificate(content)
        details = _extract_cert_details(cert, content)
        return {
            "artifact_type": "x509_certificate",
            "certificates": [details],
            "public_key": None,
            "csr": None,
            "summary": {"certificate_count": 1, "primary_subject": details["common_name"]},
        }
    except Exception:
        pass

    try:
        pub_key = serialization.load_der_public_key(content)
        pub_info = _extract_public_key_info(pub_key)
        return {
            "artifact_type": "public_key",
            "certificates": [],
            "public_key": {
                **pub_info,
                "fingerprint_sha256": hashlib.sha256(content).hexdigest(),
                "spki_size_bytes": len(content),
            },
            "csr": None,
            "summary": {"algorithm": pub_info["algorithm"], "key_size": pub_info["key_size"]},
        }
    except Exception as exc:
        raise ValueError(f"Unsupported or malformed PKI artifact: {exc}") from exc
