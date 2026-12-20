from typing import Any, Dict, List, Optional


ALGORITHM_CATALOG: Dict[str, Dict[str, Any]] = {
    "RSA-1024": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "RSA-1024",
        "security_classification": "Weak/Legacy",
        "standardization_status": "Deprecated (NIST SP 800-131A Rev. 2)",
        "quantum_vulnerability": "Weak (Classical & Quantum)",
    },
    "RSA-2048": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "RSA-2048",
        "security_classification": "Classical",
        "standardization_status": "Standardized (FIPS 186-5; Quantum-Vulnerable per NIST IR 8547)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "RSA-3072": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "RSA-3072",
        "security_classification": "Classical",
        "standardization_status": "Standardized (FIPS 186-5; Quantum-Vulnerable per NIST IR 8547)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "RSA-4096": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "RSA-4096",
        "security_classification": "Classical",
        "standardization_status": "Standardized (FIPS 186-5; Quantum-Vulnerable per NIST IR 8547)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "ECDSA P-256": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "secp256r1 (P-256)",
        "security_classification": "Classical",
        "standardization_status": "Standardized (FIPS 186-5; Quantum-Vulnerable per NIST IR 8547)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "ECDSA P-384": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "secp384r1 (P-384)",
        "security_classification": "Classical",
        "standardization_status": "Standardized (FIPS 186-5; Quantum-Vulnerable per NIST IR 8547)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "ECDSA P-521": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "secp521r1 (P-521)",
        "security_classification": "Classical",
        "standardization_status": "Standardized (FIPS 186-5; Quantum-Vulnerable per NIST IR 8547)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "Ed25519": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "Ed25519",
        "security_classification": "Classical",
        "standardization_status": "Standardized (RFC 8032 / FIPS 186-5; Quantum-Vulnerable)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "Ed448": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "Ed448",
        "security_classification": "Classical",
        "standardization_status": "Standardized (RFC 8032 / FIPS 186-5; Quantum-Vulnerable)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "X25519": {
        "cryptographic_function": "key_establishment",
        "parameter_set": "X25519",
        "security_classification": "Classical",
        "standardization_status": "Standardized (RFC 7748; Quantum-Vulnerable)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "X448": {
        "cryptographic_function": "key_establishment",
        "parameter_set": "X448",
        "security_classification": "Classical",
        "standardization_status": "Standardized (RFC 7748; Quantum-Vulnerable)",
        "quantum_vulnerability": "Quantum-Vulnerable (Shor)",
    },
    "ML-KEM-512": {
        "cryptographic_function": "key_establishment",
        "parameter_set": "ML-KEM-512 (Category 1)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 203, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
    "ML-KEM-768": {
        "cryptographic_function": "key_establishment",
        "parameter_set": "ML-KEM-768 (Category 3)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 203, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
    "ML-KEM-1024": {
        "cryptographic_function": "key_establishment",
        "parameter_set": "ML-KEM-1024 (Category 5)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 203, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
    "ML-DSA-44": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "ML-DSA-44 (Category 2)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 204, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
    "ML-DSA-65": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "ML-DSA-65 (Category 3)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 204, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
    "ML-DSA-87": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "ML-DSA-87 (Category 5)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 204, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
    "SLH-DSA": {
        "cryptographic_function": "digital_signature",
        "parameter_set": "SLH-DSA (128/192/256 s/f)",
        "security_classification": "Post-Quantum",
        "standardization_status": "Final Standard (NIST FIPS 205, 2024-08-13)",
        "quantum_vulnerability": "Quantum-Resistant",
    },
}


def normalize_algorithm_name(raw_name: str, key_size: Optional[int] = None, curve_name: Optional[str] = None) -> str:
    lower = (raw_name or "").lower()
    if "rsa" in lower:
        size = key_size or (2048 if "2048" in lower else 3072 if "3072" in lower else 4096 if "4096" in lower else 1024 if "1024" in lower else None)
        return f"RSA-{size}" if size else "RSA"
    if "ecdsa" in lower or "ec" == lower or (curve_name and "secp" in curve_name.lower()):
        curve = (curve_name or lower).lower()
        if "256" in curve or "p-256" in curve:
            return "ECDSA P-256"
        if "384" in curve or "p-384" in curve:
            return "ECDSA P-384"
        if "521" in curve or "p-521" in curve:
            return "ECDSA P-521"
        return "ECDSA"
    if "ed25519" in lower:
        return "Ed25519"
    if "ed448" in lower:
        return "Ed448"
    if "x25519" in lower:
        return "X25519"
    if "x448" in lower:
        return "X448"
    if "ml-dsa-44" in lower or "mldsa44" in lower:
        return "ML-DSA-44"
    if "ml-dsa-65" in lower or "mldsa65" in lower:
        return "ML-DSA-65"
    if "ml-dsa-87" in lower or "mldsa87" in lower:
        return "ML-DSA-87"
    if "ml-kem-512" in lower or "mlkem512" in lower:
        return "ML-KEM-512"
    if "ml-kem-768" in lower or "mlkem768" in lower:
        return "ML-KEM-768"
    if "ml-kem-1024" in lower or "mlkem1024" in lower:
        return "ML-KEM-1024"
    if "slh-dsa" in lower or "sphincs" in lower:
        return "SLH-DSA"
    if "dh" in lower:
        return f"DH-{key_size}" if key_size else "DH"
    return raw_name or "Unknown or unsupported algorithm."


def detect_algorithms_from_parsed(parsed: Dict[str, Any]) -> List[Dict[str, Any]]:
    detected: List[Dict[str, Any]] = []

    def _build_entry(
        alg_name: str,
        key_size: Optional[int],
        source: str,
        cert_index: Optional[int] = None,
    ) -> Dict[str, Any]:
        meta = ALGORITHM_CATALOG.get(alg_name)
        if not meta:
            return {
                "algorithm_name": alg_name if alg_name else "Unknown or unsupported algorithm.",
                "cryptographic_function": "unknown",
                "parameter_set": alg_name or "Unknown",
                "key_size": key_size,
                "security_classification": "Unknown",
                "standardization_status": "Unverified / Unknown",
                "quantum_vulnerability": "Unknown",
                "identification_source": source,
                "detection_confidence": "LOW",
                "cert_index": cert_index,
            }
        return {
            "algorithm_name": alg_name,
            "cryptographic_function": meta["cryptographic_function"],
            "parameter_set": meta["parameter_set"],
            "key_size": key_size,
            "security_classification": meta["security_classification"],
            "standardization_status": meta["standardization_status"],
            "quantum_vulnerability": meta["quantum_vulnerability"],
            "identification_source": source,
            "detection_confidence": "HIGH",
            "cert_index": cert_index,
        }

    for idx, cert in enumerate(parsed.get("certificates", [])):
        pub_norm = normalize_algorithm_name(
            cert.get("public_key_algorithm", ""),
            cert.get("public_key_size"),
            cert.get("curve_name"),
        )
        detected.append(_build_entry(pub_norm, cert.get("public_key_size"), "X.509 SubjectPublicKeyInfo", idx))

        # Hash function in signature algorithm
        sig_alg = (cert.get("signature_algorithm") or "").lower()
        if "sha1" in sig_alg or "md5" in sig_alg:
            hash_name = "SHA-1" if "sha1" in sig_alg else "MD5"
            detected.append({
                "algorithm_name": hash_name,
                "cryptographic_function": "hash_function",
                "parameter_set": hash_name,
                "key_size": 160 if hash_name == "SHA-1" else 128,
                "security_classification": "Weak/Legacy",
                "standardization_status": "Disallowed for signatures (NIST SP 800-131A)",
                "quantum_vulnerability": "Weak (Classical Collision & Grover)",
                "identification_source": "X.509 SignatureAlgorithm OID",
                "detection_confidence": "HIGH",
                "cert_index": idx,
            })
        elif "sha256" in sig_alg or "sha384" in sig_alg or "sha512" in sig_alg:
            h = "SHA-256" if "sha256" in sig_alg else "SHA-384" if "sha384" in sig_alg else "SHA-512"
            bits = 256 if h == "SHA-256" else 384 if h == "SHA-384" else 512
            detected.append({
                "algorithm_name": h,
                "cryptographic_function": "hash_function",
                "parameter_set": h,
                "key_size": bits,
                "security_classification": "Classical",
                "standardization_status": "Standardized (NIST FIPS 180-4)",
                "quantum_vulnerability": "Quantum-Resistant (Grover halved security still >=128-bit)" if bits >= 256 else "Weak",
                "identification_source": "X.509 SignatureAlgorithm OID",
                "detection_confidence": "HIGH",
                "cert_index": idx,
            })

    if parsed.get("public_key") and not parsed.get("certificates"):
        pk = parsed["public_key"]
        norm = normalize_algorithm_name(pk.get("algorithm", ""), pk.get("key_size"), pk.get("curve_name"))
        detected.append(_build_entry(norm, pk.get("key_size"), "PublicKey SPKI"))

    return detected
