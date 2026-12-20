from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, ed448, ed25519, mldsa, padding, rsa


def _verify_cert_signature(child_pem: str, issuer_pem: str) -> bool:
    try:
        child = x509.load_pem_x509_certificate(child_pem.encode("utf-8"))
        issuer = x509.load_pem_x509_certificate(issuer_pem.encode("utf-8"))
        pub = issuer.public_key()
        if isinstance(pub, rsa.RSAPublicKey):
            pub.verify(child.signature, child.tbs_certificate_bytes, padding.PKCS1v15(), child.signature_hash_algorithm)
            return True
        if isinstance(pub, ec.EllipticCurvePublicKey):
            pub.verify(child.signature, child.tbs_certificate_bytes, ec.ECDSA(child.signature_hash_algorithm))
            return True
        if isinstance(pub, (ed25519.Ed25519PublicKey, ed448.Ed448PublicKey)):
            pub.verify(child.signature, child.tbs_certificate_bytes)
            return True
        if isinstance(pub, (mldsa.MLDSA44PublicKey, mldsa.MLDSA65PublicKey, mldsa.MLDSA87PublicKey)):
            pub.verify(child.signature, child.tbs_certificate_bytes)
            return True
        return False
    except Exception:
        return False


def analyze_certificate_chain(
    certs: List[Dict[str, Any]],
    trust_anchors: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Order certificates into a chain (leaf -> intermediate -> root), check signatures,
    validity periods, BasicConstraints, and Trust Anchors.
    Explicitly states that CRL/OCSP revocation checking is not performed.
    """
    if not certs:
        return {
            "chain_depth": 0,
            "total_chain_size_bytes": 0,
            "has_root": False,
            "has_intermediate": False,
            "has_leaf": False,
            "missing_intermediate": False,
            "is_ordered": False,
            "path_validation_status": "EMPTY",
            "revocation_checked": False,
            "revocation_note": "CRL and OCSP revocation status has not been checked.",
            "ordered_certs": [],
            "notes": ["No certificates provided for chain analysis."],
        }

    by_subject = {c["subject_dn"]: c for c in certs}
    issuers_set = {c["issuer_dn"] for c in certs}

    # Find leaf: a cert whose subject_dn is NOT the issuer_dn of another cert (excluding self-signed)
    leaves = [c for c in certs if not c.get("is_self_signed") and c["subject_dn"] not in issuers_set]
    start_cert = leaves[0] if leaves else certs[0]

    ordered: List[Dict[str, Any]] = [start_cert]
    visited = {start_cert["fingerprint_sha256"]}
    current = start_cert

    while not current.get("is_self_signed"):
        issuer_dn = current["issuer_dn"]
        parent = by_subject.get(issuer_dn)
        if parent and parent["fingerprint_sha256"] not in visited:
            ordered.append(parent)
            visited.add(parent["fingerprint_sha256"])
            current = parent
        else:
            break

    # Assign chain positions
    total = len(ordered)
    notes: List[str] = []
    now = datetime.now(timezone.utc)
    any_expired = False
    sig_broken = False
    trusted_by_anchor = False

    for idx, c in enumerate(ordered):
        if c.get("is_self_signed") and c.get("is_ca"):
            c["chain_position"] = "root"
        elif idx == 0 and not c.get("is_ca"):
            c["chain_position"] = "leaf"
        else:
            c["chain_position"] = "intermediate"

        vt = c["valid_to"]
        if vt.tzinfo is None:
            vt = vt.replace(tzinfo=timezone.utc)
        if vt < now:
            any_expired = True
            notes.append(f"Certificate '{c['common_name']}' is expired (valid_to={vt.isoformat()}).")

        # Verify signature against parent in chain
        if idx + 1 < total:
            parent = ordered[idx + 1]
            if not parent.get("is_ca"):
                notes.append(f"Issuer '{parent['common_name']}' lacks BasicConstraints CA=True.")
            ku = parent.get("key_usage") or {}
            if ku and not ku.get("key_cert_sign", False):
                notes.append(f"Issuer '{parent['common_name']}' lacks KeyUsage keyCertSign.")
            if not _verify_cert_signature(c["certificate_pem"], parent["certificate_pem"]):
                sig_broken = True
                notes.append(f"Cryptographic signature verification failed between '{c['common_name']}' and '{parent['common_name']}'.")

    top_cert = ordered[-1]
    missing_intermediate = False

    # Check trust anchors
    if trust_anchors:
        for anchor in trust_anchors:
            if not anchor.get("is_enabled", True):
                continue
            if top_cert["fingerprint_sha256"] == anchor["fingerprint_sha256"]:
                trusted_by_anchor = True
                notes.append(f"Top certificate matches enabled Trust Anchor '{anchor['name']}'.")
                break
            if top_cert["issuer_dn"] == anchor["subject_dn"]:
                if _verify_cert_signature(top_cert["certificate_pem"], anchor["certificate_pem"]):
                    trusted_by_anchor = True
                    notes.append(f"Chain top signed by enabled Trust Anchor '{anchor['name']}'.")
                    break

    if not top_cert.get("is_self_signed") and not trusted_by_anchor:
        missing_intermediate = True
        notes.append(
            f"Chain terminates at non-self-signed certificate '{top_cert['common_name']}'. "
            f"Missing intermediate or root CA for issuer '{top_cert['issuer_dn']}'."
        )

    if sig_broken:
        status = "SIGNATURE_INVALID"
    elif any_expired:
        status = "EXPIRED_IN_CHAIN"
    elif missing_intermediate:
        status = "INCOMPLETE_CHAIN"
    elif trusted_by_anchor:
        status = "VALID_TRUSTED"
    elif top_cert.get("is_self_signed"):
        status = "SELF_SIGNED_UNTRUSTED_ANCHOR"
        notes.append("Root certificate is self-signed but not present in configured Trust Anchors.")
    else:
        status = "PARSED_ONLY"

    has_root = any(c.get("chain_position") == "root" for c in ordered)
    has_intermediate = any(c.get("chain_position") == "intermediate" for c in ordered)
    has_leaf = any(c.get("chain_position") == "leaf" for c in ordered)

    return {
        "chain_depth": len(ordered),
        "total_chain_size_bytes": sum(c.get("cert_size_bytes", 0) for c in ordered),
        "has_root": has_root,
        "has_intermediate": has_intermediate,
        "has_leaf": has_leaf,
        "missing_intermediate": missing_intermediate,
        "is_ordered": len(ordered) == len(certs),
        "path_validation_status": status,
        "revocation_checked": False,
        "revocation_note": "CRL and OCSP revocation status has not been checked.",
        "ordered_certs": ordered,
        "notes": notes,
    }
