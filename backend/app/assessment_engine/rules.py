from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


SCORE_METHODOLOGY_NOTE = (
    "Application-defined assessment score (0-100, higher = lower risk / higher PQC readiness). "
    "This is NOT an official NIST security rating. It starts at 100 and deducts weighted penalties "
    "for Critical (-35), High (-20), Medium (-10), and Low (-4) rule-based findings, bounded to [0, 100]."
)

PRIORITY_METHODOLOGY = {
    "Immediate": "Assigned when Critical findings exist (expired cert, SHA-1/MD5, RSA<2048) OR long-lived CA/sensitive data (>=10 yrs) faces Harvest-Now-Decrypt-Later exposure.",
    "High Priority": "Assigned when High risk findings exist (quantum-vulnerable RSA/ECDSA in high-criticality or >=5-year confidentiality systems).",
    "Planned": "Assigned when quantum-vulnerable classical algorithms operate in standard/short-lived contexts without immediate classical compromise.",
    "Monitor": "Assigned when Post-Quantum (FIPS 203/204/205) algorithms are already deployed and configuration is sound.",
}


def run_rule_based_assessment(
    parsed: Dict[str, Any],
    detected_algorithms: List[Dict[str, Any]],
    chain_result: Optional[Dict[str, Any]],
    use_case: str = "TLS/HTTPS Server Authentication",
    confidentiality_lifetime_years: int = 5,
    dependency_criticality: str = "High",
) -> Dict[str, Any]:
    """
    Centralized, explainable rule-based PKI security assessment engine.
    Returns overall_risk_level, app_assessment_score, migration_priority, findings, and summary.
    """
    findings: List[Dict[str, Any]] = []
    certs = parsed.get("certificates", [])
    now = datetime.now(timezone.utc)

    # 1. Certificate-level rules (validity, signature hash, configuration)
    for cert in certs:
        cn = cert.get("common_name", "Certificate")
        vt = cert.get("valid_to")
        if vt:
            if vt.tzinfo is None:
                vt = vt.replace(tzinfo=timezone.utc)
            if vt < now:
                findings.append({
                    "rule_id": "QS-VAL-001",
                    "title": f"Expired Certificate: {cn}",
                    "category": "Validity",
                    "risk_level": "Critical",
                    "detected_value": f"Expired on {vt.strftime('%Y-%m-%d')}",
                    "simple_explanation": f"The certificate '{cn}' has passed its expiration date and is no longer valid.",
                    "technical_explanation": f"X.509 notAfter timestamp ({vt.isoformat()}) is earlier than current UTC time.",
                    "security_impact": "Clients will reject connections or signatures, causing service outages or unsafe trust overrides.",
                    "evidence_reference": "RFC 5280 Section 4.1.2.5 (Validity)",
                    "recommended_action": "Immediately revoke/retire the expired certificate and reissue using an approved algorithm.",
                })
            elif (vt - now).days <= 30:
                findings.append({
                    "rule_id": "QS-VAL-002",
                    "title": f"Certificate Expiring Soon: {cn}",
                    "category": "Validity",
                    "risk_level": "Medium",
                    "detected_value": f"Expires in {(vt - now).days} days",
                    "simple_explanation": f"The certificate '{cn}' will expire within 30 days.",
                    "technical_explanation": f"notAfter ({vt.isoformat()}) is within 30 days of current UTC time.",
                    "security_impact": "Imminent expiration risks service disruption if automated renewal is not configured.",
                    "evidence_reference": "RFC 5280 Section 4.1.2.5",
                    "recommended_action": "Schedule renewal and evaluate PQC or hybrid migration during certificate rotation.",
                })

        # Missing KeyUsage on CA
        if cert.get("is_ca"):
            ku = cert.get("key_usage") or {}
            if not ku.get("key_cert_sign", False):
                findings.append({
                    "rule_id": "QS-CFG-001",
                    "title": f"CA Certificate Missing keyCertSign Usage: {cn}",
                    "category": "Configuration",
                    "risk_level": "High",
                    "detected_value": "BasicConstraints CA=True without KeyUsage keyCertSign",
                    "simple_explanation": "This Certificate Authority certificate does not explicitly permit signing other certificates.",
                    "technical_explanation": "RFC 5280 requires KeyUsage keyCertSign to be asserted on CA certificates with BasicConstraints cA=TRUE.",
                    "security_impact": "Strict X.509 validators may reject the entire certificate chain.",
                    "evidence_reference": "RFC 5280 Section 4.2.1.3 & 4.2.1.9",
                    "recommended_action": "Reissue CA certificate with BasicConstraints CA=True and KeyUsage keyCertSign.",
                })

    # 2. Chain-level rules
    if chain_result and certs:
        if chain_result.get("missing_intermediate"):
            findings.append({
                "rule_id": "QS-CHN-001",
                "title": "Incomplete Certificate Chain (Missing Intermediate/Root)",
                "category": "Chain",
                "risk_level": "Medium",
                "detected_value": f"Status: {chain_result.get('path_validation_status')}",
                "simple_explanation": "The uploaded certificate chain is missing one or more intermediate or root CA certificates.",
                "technical_explanation": "Chain builder could not resolve the top issuer DN to a self-signed root or configured Trust Anchor.",
                "security_impact": "Clients without cached intermediates may fail path validation.",
                "evidence_reference": "RFC 5280 Section 6 (Certification Path Validation)",
                "recommended_action": "Provide the complete intermediate CA chain and configure trusted root anchors.",
            })
        if chain_result.get("path_validation_status") == "SIGNATURE_INVALID":
            findings.append({
                "rule_id": "QS-CHN-002",
                "title": "Broken Cryptographic Signature in Certificate Chain",
                "category": "Chain",
                "risk_level": "Critical",
                "detected_value": "Signature verification failed against parent CA",
                "simple_explanation": "A certificate's digital signature does not match its parent issuer certificate.",
                "technical_explanation": "Cryptographic signature verification failed during chain path verification.",
                "security_impact": "Indicates tampering, corruption, or mismatched issuer certificate.",
                "evidence_reference": "RFC 5280 Section 6.1.3",
                "recommended_action": "Do not trust this chain; inspect issuer certificates and re-obtain valid signed artifacts.",
            })

    # 3. Algorithm-level rules
    quantum_vulnerable_count = 0
    seen_alg_rules = set()
    for alg in detected_algorithms:
        name = alg["algorithm_name"]
        func = alg["cryptographic_function"]
        qv = alg["quantum_vulnerability"]
        key_size = alg.get("key_size")

        if name in {"SHA-1", "MD5"} and ("HASH", name) not in seen_alg_rules:
            seen_alg_rules.add(("HASH", name))
            findings.append({
                "rule_id": "QS-ALG-001",
                "title": f"Cryptographically Broken Hash Function: {name}",
                "category": "Key Strength",
                "risk_level": "Critical",
                "detected_value": name,
                "simple_explanation": f"{name} is broken against classical collision attacks and is disallowed in modern PKI.",
                "technical_explanation": f"Signature algorithm uses {name}, which suffers from practical collision attacks.",
                "security_impact": "Attackers can forge certificates or signatures without needing a quantum computer.",
                "evidence_reference": "NIST SP 800-131A Rev. 2",
                "recommended_action": "Immediately replace with SHA-256/SHA-384 or migrate to ML-DSA.",
            })

        if name.startswith("RSA-") and key_size and key_size < 2048 and ("RSA_WEAK", name) not in seen_alg_rules:
            seen_alg_rules.add(("RSA_WEAK", name))
            quantum_vulnerable_count += 1
            findings.append({
                "rule_id": "QS-ALG-002",
                "title": f"Insufficient RSA Key Strength: {name}",
                "category": "Key Strength",
                "risk_level": "Critical",
                "detected_value": f"{key_size} bits",
                "simple_explanation": f"RSA keys smaller than 2048 bits are vulnerable to classical factoring attacks today.",
                "technical_explanation": f"RSA-{key_size} provides less than 112 bits of classical security and is disallowed.",
                "security_impact": "Vulnerable to classical factorization and quantum Shor's algorithm.",
                "evidence_reference": "NIST SP 800-131A Rev. 2",
                "recommended_action": "Immediately retire RSA keys <2048 bits and migrate to ML-DSA or hybrid certificates.",
            })
            continue

        if "Quantum-Vulnerable" in qv and ("QV", name) not in seen_alg_rules:
            seen_alg_rules.add(("QV", name))
            quantum_vulnerable_count += 1

            # Context-aware risk classification (NOT every RSA/ECC cert is Critical!)
            is_ca_or_long_lived = (
                use_case in {"Certificate Authority (CA)", "Enterprise PKI"}
                or confidentiality_lifetime_years >= 10
            )
            if is_ca_or_long_lived and dependency_criticality in {"Critical", "High"}:
                r_level = "High"
            elif confidentiality_lifetime_years >= 5 or dependency_criticality in {"Critical", "High"}:
                r_level = "High" if use_case in {"TLS/HTTPS Server Authentication", "VPN / Secure Communication", "Code Signing"} else "Medium"
            else:
                r_level = "Medium"

            target_pqc = "ML-KEM-768" if func == "key_establishment" else "ML-DSA-44 / ML-DSA-65"
            findings.append({
                "rule_id": "QS-PQC-001",
                "title": f"Quantum-Vulnerable Classical Algorithm: {name}",
                "category": "Quantum Vulnerability",
                "risk_level": r_level,
                "detected_value": f"{name} ({func})",
                "simple_explanation": (
                    f"{name} is secure against today's classical computers, but is theoretically vulnerable "
                    "to future cryptographically relevant quantum computers running Shor's algorithm."
                ),
                "technical_explanation": (
                    f"{name} relies on integer factorization or discrete logarithm hardness. "
                    f"For use case '{use_case}' with {confidentiality_lifetime_years}-year lifetime and "
                    f"{dependency_criticality} criticality, this introduces post-quantum transition urgency."
                ),
                "security_impact": (
                    "Long-lived certificates, root CAs, and encrypted traffic captured today ('Harvest Now, Decrypt Later') "
                    "face future quantum decryption or signature forgery risks."
                ),
                "evidence_reference": "NIST IR 8547 (Transition to Post-Quantum Cryptography Standards)",
                "recommended_action": f"Plan phased migration to {target_pqc} (or approved hybrid transition where supported).",
            })

        if "Quantum-Resistant" in qv and func in {"digital_signature", "key_establishment"} and ("PQC", name) not in seen_alg_rules:
            seen_alg_rules.add(("PQC", name))
            findings.append({
                "rule_id": "QS-PQC-002",
                "title": f"Post-Quantum Algorithm Detected: {name}",
                "category": "Compatibility",
                "risk_level": "Low",
                "detected_value": f"{name} ({alg['standardization_status']})",
                "simple_explanation": f"{name} is a standardized post-quantum algorithm designed to resist quantum attacks.",
                "technical_explanation": f"Detected {name} ({func}), standardized under {alg['standardization_status']}.",
                "security_impact": "Provides quantum resistance; verify client/HSM interoperability and certificate size budgets.",
                "evidence_reference": "NIST FIPS 203 / FIPS 204 / FIPS 205",
                "recommended_action": "Monitor ecosystem interoperability, MTU/chain size overhead, and NIST errata updates.",
            })

    if not findings:
        findings.append({
            "rule_id": "QS-GEN-000",
            "title": "No Critical Issues Detected",
            "category": "Configuration",
            "risk_level": "Low",
            "detected_value": "Baseline check complete",
            "simple_explanation": "No immediate configuration or cryptographic failures were flagged.",
            "technical_explanation": "Parsed artifact passed baseline structural and algorithm checks.",
            "security_impact": "Minimal immediate impact; continue monitoring standards and expiration.",
            "evidence_reference": "QuantumShield Baseline Ruleset",
            "recommended_action": "Maintain inventory and periodic reassessment.",
        })

    # Compute overall risk level and application-defined score
    levels = [f["risk_level"] for f in findings]
    if "Critical" in levels:
        overall_risk = "Critical"
    elif "High" in levels:
        overall_risk = "High"
    elif "Medium" in levels:
        overall_risk = "Medium"
    else:
        overall_risk = "Low"

    penalties = {"Critical": 35, "High": 20, "Medium": 10, "Low": 4}
    score = 100.0 - sum(penalties.get(f["risk_level"], 0) for f in findings)
    score = max(0.0, min(100.0, round(score, 1)))

    # Migration priority
    if overall_risk == "Critical" or (quantum_vulnerable_count > 0 and confidentiality_lifetime_years >= 10 and dependency_criticality == "Critical"):
        migration_priority = "Immediate"
    elif overall_risk == "High":
        migration_priority = "High Priority"
    elif quantum_vulnerable_count > 0:
        migration_priority = "Planned"
    else:
        migration_priority = "Monitor"

    summary_text = (
        f"Rule-based assessment completed for {use_case}. "
        f"Identified {len(findings)} finding(s) with overall risk level '{overall_risk}', "
        f"{quantum_vulnerable_count} quantum-vulnerable algorithm configuration(s), "
        f"and migration priority '{migration_priority}'."
    )

    return {
        "overall_risk_level": overall_risk,
        "app_assessment_score": score,
        "score_methodology_note": SCORE_METHODOLOGY_NOTE,
        "quantum_vulnerable_count": quantum_vulnerable_count,
        "migration_priority": migration_priority,
        "priority_methodology": PRIORITY_METHODOLOGY[migration_priority],
        "findings": findings,
        "summary_text": summary_text,
    }
