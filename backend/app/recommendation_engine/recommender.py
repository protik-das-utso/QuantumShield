from typing import Any, Dict, List


def generate_migration_recommendations(
    detected_algorithms: List[Dict[str, Any]],
    assessment_result: Dict[str, Any],
    use_case: str,
    confidentiality_lifetime_years: int,
) -> List[Dict[str, Any]]:
    """
    Generate traceable, standards-backed migration recommendations.
    Never claims migration is complete simply because a recommendation is generated.
    """
    recs: List[Dict[str, Any]] = []
    priority = assessment_result["migration_priority"]
    seen = set()

    for alg in detected_algorithms:
        name = alg["algorithm_name"]
        func = alg["cryptographic_function"]
        qv = alg["quantum_vulnerability"]
        if name in seen:
            continue
        seen.add(name)

        if name in {"SHA-1", "MD5"}:
            recs.append({
                "recommended_action": f"Eliminate deprecated hash function {name} immediately",
                "reason": f"{name} is broken against classical collision attacks and unsafe for PKI signatures.",
                "priority": "Immediate",
                "relevant_algorithm": name,
                "proposed_alternative": "SHA-256 / SHA-384 (or ML-DSA-44/65)",
                "expected_challenges": "Legacy client compatibility if ancient systems rely on SHA-1 certificates.",
                "implementation_considerations": "Reissue affected certificates with SHA-256 or transition directly to ML-DSA.",
                "supporting_source_or_rule": "Rule QS-ALG-001 / NIST SP 800-131A Rev. 2",
                "confidence_level": "High",
            })
        elif "Quantum-Vulnerable" in qv:
            if func == "key_establishment":
                proposed = "X25519 + ML-KEM-768 (Hybrid) -> ML-KEM-768 (FIPS 203)"
                challenges = "Handshake size increase (~2.3 KB); requires TLS 1.3 / IKEv2 stack updates."
            else:
                proposed = "ML-DSA-65 (FIPS 204)" if use_case in {"Certificate Authority (CA)", "Enterprise PKI", "Code Signing", "Document Signing"} else "ML-DSA-44 (FIPS 204)"
                challenges = "Signature/key size growth (~3.7-5.6 KB per cert); HSM firmware & X.509 client compatibility."

            recs.append({
                "recommended_action": f"Plan migration from {name} to {proposed} for {use_case}",
                "reason": (
                    f"{name} is vulnerable to Shor's algorithm on future quantum computers. "
                    f"With {confidentiality_lifetime_years}-year confidentiality lifetime, proactive crypto-agility is required."
                ),
                "priority": priority,
                "relevant_algorithm": name,
                "proposed_alternative": proposed,
                "expected_challenges": challenges,
                "implementation_considerations": (
                    "Validate protocol/HSM support in staging before production rollout. "
                    "Generating this recommendation does not complete migration; track through Phases 1-6."
                ),
                "supporting_source_or_rule": "Rule QS-PQC-001 / NIST IR 8547 / NIST FIPS 203 & 204",
                "confidence_level": "High",
            })
        elif "Quantum-Resistant" in qv and func in {"digital_signature", "key_establishment"}:
            recs.append({
                "recommended_action": f"Maintain and monitor {name} deployment for interoperability",
                "reason": f"{name} is a standardized NIST post-quantum algorithm.",
                "priority": "Monitor",
                "relevant_algorithm": name,
                "proposed_alternative": "Already Post-Quantum (Monitor NIST errata & hybrid policies)",
                "expected_challenges": "Larger certificate chain sizes and potential legacy client rejections.",
                "implementation_considerations": "Monitor MTU fragmentation, client trust stores, and CRL/OCSP readiness.",
                "supporting_source_or_rule": "Rule QS-PQC-002 / NIST FIPS 203 & 204",
                "confidence_level": "High",
            })

    if not recs:
        recs.append({
            "recommended_action": "Inventory cryptographic assets and re-evaluate",
            "reason": "No recognized asymmetric algorithms were matched in this artifact.",
            "priority": "Planned",
            "relevant_algorithm": "Unknown",
            "proposed_alternative": "ML-DSA-44 / ML-DSA-65 or ML-KEM-768",
            "expected_challenges": "Unrecognized OIDs or custom formats require manual inspection.",
            "implementation_considerations": "Verify artifact encoding and re-run discovery.",
            "supporting_source_or_rule": "QuantumShield Discovery Baseline",
            "confidence_level": "Medium",
        })

    return recs


def generate_six_phase_roadmap(
    use_case: str,
    migration_priority: str,
    detected_algorithms: List[Dict[str, Any]],
) -> Dict[str, Any]:
    alg_names = ", ".join(sorted({a["algorithm_name"] for a in detected_algorithms})) or "Detected PKI Algorithms"

    phases = [
        {
            "phase_number": 1,
            "phase_name": "Phase 1: Cryptographic Discovery",
            "status": "Completed for this artifact" if detected_algorithms else "In Progress",
            "objectives": [
                "Inventory cryptographic assets, certificates, and public keys",
                f"Identify vulnerable algorithms ({alg_names})",
                f"Map system dependencies for {use_case}",
                "Identify critical high-exposure systems",
            ],
        },
        {
            "phase_number": 2,
            "phase_name": "Phase 2: Risk Assessment",
            "status": "Completed",
            "objectives": [
                "Assess theoretical quantum vulnerability (Shor's algorithm exposure)",
                "Evaluate data confidentiality lifetime & Harvest-Now-Decrypt-Later exposure",
                f"Prioritize migration ({migration_priority})",
                "Identify operational, HSM, and legacy client constraints",
            ],
        },
        {
            "phase_number": 3,
            "phase_name": "Phase 3: PQC Readiness",
            "status": "Next Step" if migration_priority in {"Immediate", "High Priority"} else "Pending",
            "objectives": [
                "Review standardized algorithms (NIST FIPS 203, FIPS 204, FIPS 205)",
                "Check OpenSSL, TLS 1.3, and PKI library support",
                "Assess HSM firmware and certificate infrastructure compatibility",
                "Test interoperability and MTU impact in a controlled staging environment",
            ],
        },
        {
            "phase_number": 4,
            "phase_name": "Phase 4: Hybrid Transition",
            "status": "Pending",
            "objectives": [
                "Evaluate approved hybrid mechanisms (e.g., X25519+ML-KEM-768, Composite/Dual signatures)",
                "Perform controlled deployment planning",
                "Monitor handshake latency, certificate chain size, and compatibility",
                "Enforce downgrade-resistant protocol policies",
            ],
        },
        {
            "phase_number": 5,
            "phase_name": "Phase 5: Full Migration",
            "status": "Pending",
            "objectives": [
                "Replace quantum-vulnerable components according to approved NIST/organizational policy",
                "Reissue end-entity and intermediate certificates with PQC keys",
                "Update enterprise trust stores and rotate keys",
                "Update cryptographic governance and compliance policies",
            ],
        },
        {
            "phase_number": 6,
            "phase_name": "Phase 6: Continuous Monitoring",
            "status": "Ongoing",
            "objectives": [
                "Monitor NIST, IETF LAMPS, and TLS standards updates",
                "Review algorithm lifecycle and certificate expiration timelines",
                "Track CRL/OCSP revocation infrastructure",
                "Reassess vulnerabilities and update migration priorities",
            ],
        },
    ]

    return {
        "roadmap_title": f"6-Phase PQC Migration Roadmap — {use_case} ({migration_priority})",
        "phases": phases,
    }
