from typing import Any, Dict, List


USE_CASE_PROFILES: Dict[str, Dict[str, Any]] = {
    "Certificate Authority (CA)": {
        "required_function": "digital_signature",
        "recommended_category": "ML-DSA-65 / ML-DSA-87 or SLH-DSA (Root CA)",
        "size_sensitivity": "Low",
        "latency_sensitivity": "Low",
        "protocol_constraints": "X.509 v3 Root/Intermediate CA chains; long validity (10-20 years).",
        "hsm_dependency": "High",
        "ecosystem_maturity": "Emerging (OpenSSL 3.5+/4.0, BouncyCastle; HSM firmware updates required)",
        "migration_complexity": "High",
        "preferred_pqc": ["ML-DSA-65", "ML-DSA-87", "SLH-DSA"],
        "hybrid_guidance": "Use Composite or Dual-Root transition CAs during client upgrade windows.",
    },
    "TLS/HTTPS Server Authentication": {
        "required_function": "digital_signature + key_establishment",
        "recommended_category": "ML-KEM-768 (KEM) + ML-DSA-44/65 (Auth)",
        "size_sensitivity": "High",
        "latency_sensitivity": "High",
        "protocol_constraints": "TLS 1.3 handshake MTU fragmentation; X25519+ML-KEM-768 widely deployed.",
        "hsm_dependency": "Medium",
        "ecosystem_maturity": "High for Hybrid KEM (X25519MLKEM768); Emerging for PQC Auth Certs",
        "migration_complexity": "Medium",
        "preferred_pqc": ["ML-KEM-768", "ML-DSA-44", "ML-DSA-65"],
        "hybrid_guidance": "Deploy X25519 + ML-KEM-768 hybrid key exchange immediately; plan ML-DSA server certs as clients support them.",
    },
    "TLS Client Authentication": {
        "required_function": "digital_signature",
        "recommended_category": "ML-DSA-44 / ML-DSA-65",
        "size_sensitivity": "Medium",
        "latency_sensitivity": "Medium",
        "protocol_constraints": "mTLS handshake; client smartcards/TPM compatibility.",
        "hsm_dependency": "Medium",
        "ecosystem_maturity": "Emerging",
        "migration_complexity": "High",
        "preferred_pqc": ["ML-DSA-44", "ML-DSA-65"],
        "hybrid_guidance": "Maintain dual classical/PQC client trust stores during phased endpoint rollout.",
    },
    "Document Signing": {
        "required_function": "digital_signature",
        "recommended_category": "ML-DSA-65 / ML-DSA-87",
        "size_sensitivity": "Low",
        "latency_sensitivity": "Low",
        "protocol_constraints": "PDF/CMS/PAdES/CAdES long-term signature validation (LTV).",
        "hsm_dependency": "Medium",
        "ecosystem_maturity": "Moderate (CMS/PKCS#7 PQC OIDs standardized/in-progress)",
        "migration_complexity": "Medium",
        "preferred_pqc": ["ML-DSA-65", "ML-DSA-87"],
        "hybrid_guidance": "Dual signatures (classical + ML-DSA) preserve legal auditability and quantum resistance.",
    },
    "Code Signing": {
        "required_function": "digital_signature",
        "recommended_category": "ML-DSA-65 / ML-DSA-87 or SLH-DSA",
        "size_sensitivity": "Low",
        "latency_sensitivity": "Low",
        "protocol_constraints": "Firmware/software binaries; long verification lifetime (10+ years).",
        "hsm_dependency": "High",
        "ecosystem_maturity": "Moderate (LMS/XMSS/ML-DSA supported in modern bootloaders)",
        "migration_complexity": "Medium",
        "preferred_pqc": ["ML-DSA-65", "ML-DSA-87", "SLH-DSA"],
        "hybrid_guidance": "Dual-sign release artifacts so legacy and PQC-capable verifiers both validate.",
    },
    "Email Security / S/MIME": {
        "required_function": "digital_signature + key_establishment",
        "recommended_category": "ML-KEM-768 + ML-DSA-44/65",
        "size_sensitivity": "Low",
        "latency_sensitivity": "Low",
        "protocol_constraints": "S/MIME v4 / CMS; archived emails vulnerable to Harvest-Now-Decrypt-Later.",
        "hsm_dependency": "Low",
        "ecosystem_maturity": "Emerging",
        "migration_complexity": "High",
        "preferred_pqc": ["ML-KEM-768", "ML-DSA-44"],
        "hybrid_guidance": "Use dual-recipient CMS EnvelopedData where mail clients support PQC.",
    },
    "VPN / Secure Communication": {
        "required_function": "key_establishment + digital_signature",
        "recommended_category": "ML-KEM-768 / ML-KEM-1024 + ML-DSA-65",
        "size_sensitivity": "Medium",
        "latency_sensitivity": "High",
        "protocol_constraints": "IKEv2 (RFC 9242/9370) supports PQC KEM extensions; WireGuard/IPsec.",
        "hsm_dependency": "Medium",
        "ecosystem_maturity": "Moderate to High (IKEv2 hybrid KEM standardized)",
        "migration_complexity": "Medium",
        "preferred_pqc": ["ML-KEM-768", "ML-KEM-1024", "ML-DSA-65"],
        "hybrid_guidance": "Enable IKEv2 hybrid key exchange (ECDH + ML-KEM) first to protect tunnel traffic.",
    },
    "IoT Device Identity": {
        "required_function": "digital_signature + key_establishment",
        "recommended_category": "ML-DSA-44 / ML-KEM-512 (Constrained)",
        "size_sensitivity": "High",
        "latency_sensitivity": "High",
        "protocol_constraints": "Constrained RAM/flash, low-bandwidth links (CoAP/DTLS), long field lifetime.",
        "hsm_dependency": "High",
        "ecosystem_maturity": "Low to Emerging (Hardware secure elements rarely support PQC yet)",
        "migration_complexity": "High",
        "preferred_pqc": ["ML-DSA-44", "ML-KEM-512"],
        "hybrid_guidance": "Evaluate flash/MTU budget carefully; pure ML-DSA-44 chains (~7.8 KB) may exceed constrained packet limits.",
    },
    "Enterprise PKI": {
        "required_function": "digital_signature",
        "recommended_category": "ML-DSA-65 (Intermediate/Leaf) + ML-DSA-87 (Root)",
        "size_sensitivity": "Medium",
        "latency_sensitivity": "Medium",
        "protocol_constraints": "Active Directory / internal mTLS / SCEP / ACME automation.",
        "hsm_dependency": "High",
        "ecosystem_maturity": "Emerging",
        "migration_complexity": "High",
        "preferred_pqc": ["ML-DSA-65", "ML-DSA-87"],
        "hybrid_guidance": "Stand up parallel PQC test CA hierarchy before migrating production endpoints.",
    },
}


HYBRID_PROFILES: List[Dict[str, Any]] = [
    {
        "combination": "X25519 + ML-KEM-768",
        "approach_type": "Hybrid Key Establishment",
        "protocol_or_profile": "TLS 1.3 (draft-ietf-tls-ecdhe-mlkem) / IKEv2",
        "security_rationale": "Combines classical ECDH (X25519) with NIST FIPS 203 ML-KEM-768 so confidentiality holds if either primitive remains unbroken.",
        "communication_overhead": "+1,184 B public key + 1,088 B ciphertext (~2.3 KB extra per handshake)",
        "certificate_size_increase": "None (ephemeral key exchange only)",
        "computational_overhead": "Low (< 0.2 ms combined on modern x86_64 CPUs)",
        "interoperability": "High across modern browsers (Chrome, Firefox) and TLS 1.3 servers (OpenSSL 3.5+, Cloudflare)",
        "backward_compatibility": "High via TLS 1.3 SupportedGroups negotiation fallback",
        "downgrade_resistance": "Protected by TLS 1.3 transcript hash (Finished message); verify server group preferences",
        "standardization_maturity": "IETF Standards Track / Production Deployed",
    },
    {
        "combination": "ECDSA P-256 + ML-DSA-44 / ML-DSA-65",
        "approach_type": "Composite Signatures",
        "protocol_or_profile": "IETF LAMPS Composite ML-DSA (draft-ietf-lamps-pq-composite-sigs)",
        "security_rationale": "Binds classical ECDSA and post-quantum ML-DSA into a single atomic X.509 signature.",
        "communication_overhead": "+2,420 B to +3,309 B per signature in certificate chain",
        "certificate_size_increase": "~4.5x to 10x larger than pure ECDSA P-256 X.509 cert",
        "computational_overhead": "Moderate (both ECDSA and ML-DSA sign/verify executed)",
        "interoperability": "Low — requires both endpoints to recognize Composite OIDs",
        "backward_compatibility": "Low with legacy X.509 clients (unknown OID rejection)",
        "downgrade_resistance": "Strong (atomic composite OID prevents stripping one signature)",
        "standardization_maturity": "IETF Draft (Not yet finalized RFC)",
    },
    {
        "combination": "RSA-2048/3072 + ML-DSA-44/65",
        "approach_type": "Dual Signatures",
        "protocol_or_profile": "CMS / Document Signing / Multiple Certificates (Catalyst RFC 9763 pattern)",
        "security_rationale": "Attaches independent classical and PQC signatures or embeds PQC extensions in classical X.509.",
        "communication_overhead": "+2,420 B to +3,309 B signature + PQC public key bytes",
        "certificate_size_increase": "+3.7 KB to +5.2 KB per certificate",
        "computational_overhead": "Moderate to High (RSA signing + ML-DSA signing)",
        "interoperability": "Moderate (legacy verifiers can ignore non-critical extensions in Catalyst/Dual mode)",
        "backward_compatibility": "High for Catalyst/Dual; legacy clients validate classical signature",
        "downgrade_resistance": "Moderate (if verifier only checks classical signature, PQC bypass is possible unless policy enforces both)",
        "standardization_maturity": "RFC 9763 / IETF LAMPS",
    },
]


def evaluate_application_suitability(use_case: str, target_algorithm: str) -> Dict[str, Any]:
    profile = USE_CASE_PROFILES.get(use_case, USE_CASE_PROFILES["TLS/HTTPS Server Authentication"])
    alg_upper = target_algorithm.upper()

    # Check function mismatch (e.g. ML-KEM used for signing!)
    is_kem = "ML-KEM" in alg_upper or "X25519" in alg_upper or "ECDH" in alg_upper
    is_sig = any(k in alg_upper for k in ["ML-DSA", "SLH-DSA", "RSA", "ECDSA", "ED25519", "ED448"])

    if is_kem and profile["required_function"] == "digital_signature":
        return {
            "use_case": use_case,
            "target_algorithm": target_algorithm,
            "suitability_status": "Unsuitable",
            "protocol_support": "Not applicable (Function mismatch)",
            "hsm_compatibility": "Not applicable",
            "ecosystem_maturity": profile["ecosystem_maturity"],
            "migration_complexity": profile["migration_complexity"],
            "rationale": (
                f"{target_algorithm} is a Key-Encapsulation Mechanism (KEM) / key-agreement algorithm and "
                f"CANNOT be used for '{use_case}', which strictly requires digital signatures."
            ),
            "profile": profile,
        }

    if "RSA" in alg_upper or "ECDSA" in alg_upper or "ED25519" in alg_upper or "X25519" in alg_upper:
        return {
            "use_case": use_case,
            "target_algorithm": target_algorithm,
            "suitability_status": "Conditional",
            "protocol_support": "Universal classical support; lacks quantum resistance",
            "hsm_compatibility": "Universal",
            "ecosystem_maturity": "Mature (Legacy)",
            "migration_complexity": profile["migration_complexity"],
            "rationale": (
                f"{target_algorithm} works across existing infrastructure for '{use_case}', "
                "but is quantum-vulnerable via Shor's algorithm and requires a transition plan."
            ),
            "profile": profile,
        }

    if "SLH-DSA" in alg_upper and profile["size_sensitivity"] == "High":
        return {
            "use_case": use_case,
            "target_algorithm": target_algorithm,
            "suitability_status": "Unsuitable",
            "protocol_support": "Limited; large signature sizes (7.8 KB - 49 KB) cause severe packet fragmentation",
            "hsm_compatibility": "Limited",
            "ecosystem_maturity": "Emerging",
            "migration_complexity": "High",
            "rationale": (
                f"SLH-DSA signatures are too large and slow for latency/size-sensitive '{use_case}'. "
                "SLH-DSA is better suited for Root CAs or firmware/code signing."
            ),
            "profile": profile,
        }

    return {
        "use_case": use_case,
        "target_algorithm": target_algorithm,
        "suitability_status": "Suitable",
        "protocol_support": profile["protocol_constraints"],
        "hsm_compatibility": f"HSM dependency: {profile['hsm_dependency']} (verify vendor FIPS 203/204 firmware)",
        "ecosystem_maturity": profile["ecosystem_maturity"],
        "migration_complexity": profile["migration_complexity"],
        "rationale": (
            f"{target_algorithm} aligns with the cryptographic requirements of '{use_case}'. "
            f"Verify real client/HSM deployment compatibility before production cutover."
        ),
        "profile": profile,
    }
