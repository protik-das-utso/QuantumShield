import csv
import datetime
import json
import os
import sys
from pathlib import Path

import openpyxl
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.assessment_engine.suitability import USE_CASE_PROFILES
from app.config import ROOT_DIR, SAMPLE_CERTS_DIR, SEED_DATA_DIR
from app.core.security import hash_password
from app.database import Base, SessionLocal, engine
from app.ml_engine.predictor import train_priority_model
from app.models import (
    ApplicationRequirementModel,
    BenchmarkEvidenceModel,
    MLModelRecord,
    PqcAlgorithmModel,
    RoleModel,
    SystemSettingModel,
    TrustAnchorModel,
    UserModel,
)


def _generate_sample_certificates(db):
    now = datetime.datetime.now(datetime.timezone.utc)

    # 1. Valid RSA-2048 Cert
    rsa_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rsa_sub = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "QuantumShield Sample Lab"),
        x509.NameAttribute(NameOID.COMMON_NAME, "sample-tls.quantumshield.local"),
    ])
    rsa_cert = (
        x509.CertificateBuilder()
        .subject_name(rsa_sub)
        .issuer_name(rsa_sub)
        .public_key(rsa_priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=10))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("sample-tls.quantumshield.local")]), critical=False)
        .sign(rsa_priv, hashes.SHA256())
    )
    (SAMPLE_CERTS_DIR / "valid_rsa_2048.pem").write_bytes(rsa_cert.public_bytes(serialization.Encoding.PEM))

    # 2. Valid ECDSA P-256 Cert
    ec_priv = ec.generate_private_key(ec.SECP256R1())
    ec_sub = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "QuantumShield Sample Lab"),
        x509.NameAttribute(NameOID.COMMON_NAME, "ecdsa-api.quantumshield.local"),
    ])
    ec_cert = (
        x509.CertificateBuilder()
        .subject_name(ec_sub)
        .issuer_name(ec_sub)
        .public_key(ec_priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(ec_priv, hashes.SHA256())
    )
    (SAMPLE_CERTS_DIR / "valid_ecdsa_p256.pem").write_bytes(ec_cert.public_bytes(serialization.Encoding.PEM))

    # 3. Expired RSA-2048 Cert
    exp_cert = (
        x509.CertificateBuilder()
        .subject_name(rsa_sub)
        .issuer_name(rsa_sub)
        .public_key(rsa_priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=400))
        .not_valid_after(now - datetime.timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(rsa_priv, hashes.SHA256())
    )
    (SAMPLE_CERTS_DIR / "expired_rsa_2048.pem").write_bytes(exp_cert.public_bytes(serialization.Encoding.PEM))

    # 4. 3-Tier Certificate Chain (Root CA -> Intermediate CA -> Leaf)
    root_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    root_name = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "QuantumShield Trust"),
        x509.NameAttribute(NameOID.COMMON_NAME, "QuantumShield Sample Root CA"),
    ])
    root_cert = (
        x509.CertificateBuilder()
        .subject_name(root_name)
        .issuer_name(root_name)
        .public_key(root_priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=30))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=2), critical=True)
        .add_extension(x509.KeyUsage(
            digital_signature=True, content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True,
            encipher_only=False, decipher_only=False,
        ), critical=True)
        .sign(root_priv, hashes.SHA256())
    )

    int_priv = ec.generate_private_key(ec.SECP256R1())
    int_name = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "QuantumShield Trust"),
        x509.NameAttribute(NameOID.COMMON_NAME, "QuantumShield Sample Intermediate CA"),
    ])
    int_cert = (
        x509.CertificateBuilder()
        .subject_name(int_name)
        .issuer_name(root_name)
        .public_key(int_priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=20))
        .not_valid_after(now + datetime.timedelta(days=1825))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.KeyUsage(
            digital_signature=True, content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True,
            encipher_only=False, decipher_only=False,
        ), critical=True)
        .sign(root_priv, hashes.SHA256())
    )

    leaf_priv = ec.generate_private_key(ec.SECP256R1())
    leaf_name = x509.Name([
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "QuantumShield App"),
        x509.NameAttribute(NameOID.COMMON_NAME, "portal.quantumshield.local"),
    ])
    leaf_cert = (
        x509.CertificateBuilder()
        .subject_name(leaf_name)
        .issuer_name(int_name)
        .public_key(leaf_priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(int_priv, hashes.SHA256())
    )

    chain_pem = (
        leaf_cert.public_bytes(serialization.Encoding.PEM)
        + int_cert.public_bytes(serialization.Encoding.PEM)
        + root_cert.public_bytes(serialization.Encoding.PEM)
    )
    (SAMPLE_CERTS_DIR / "three_tier_chain.pem").write_bytes(chain_pem)
    (SAMPLE_CERTS_DIR / "root_ca_trust_anchor.pem").write_bytes(root_cert.public_bytes(serialization.Encoding.PEM))
    (SAMPLE_CERTS_DIR / "malformed_cert.pem").write_text("-----BEGIN CERTIFICATE-----\nINVALID_BASE64_DATA\n-----END CERTIFICATE-----\n")

    # Register root_cert as Trust Anchor if not present
    import hashlib
    fp = hashlib.sha256(root_cert.public_bytes(serialization.Encoding.DER)).hexdigest()
    existing_anchor = db.query(TrustAnchorModel).filter(
        (TrustAnchorModel.fingerprint_sha256 == fp) | (TrustAnchorModel.name == "QuantumShield Sample Root CA")
    ).first()
    if not existing_anchor:
        db.add(TrustAnchorModel(
            name="QuantumShield Sample Root CA",
            subject_dn=root_name.rfc4514_string(),
            fingerprint_sha256=fp,
            algorithm="RSA-2048",
            certificate_pem=root_cert.public_bytes(serialization.Encoding.PEM).decode("utf-8"),
            valid_from=root_cert.not_valid_before_utc,
            valid_to=root_cert.not_valid_after_utc,
            is_enabled=True,
        ))
        db.commit()


def _seed_roles_and_users(db):
    roles = {
        "Administrator": "Full administrative access: user/role management, trust anchors, ML training, audit logs.",
        "Researcher": "Access to assessments, evidence library, ML training, experiments, and reports.",
        "Standard User": "Can upload PKI artifacts, run assessments, and download personal reports.",
    }
    role_objs = {}
    for name, desc in roles.items():
        r = db.query(RoleModel).filter(RoleModel.name == name).first()
        if not r:
            r = RoleModel(name=name, description=desc)
            db.add(r)
            db.commit()
            db.refresh(r)
        role_objs[name] = r

    default_users = [
        ("admin@quantumshield.local", "admin", "QuantumShield Administrator", "QuantumShield Security Lab", "Admin@QuantumShield1", "Administrator"),
        ("researcher@quantumshield.local", "researcher", "Lead PQC Researcher", "QuantumShield Research Group", "Researcher@QuantumShield1", "Researcher"),
        ("user@quantumshield.local", "analyst", "PKI Security Analyst", "Enterprise PKI Team", "User@QuantumShield1", "Standard User"),
    ]
    for email, uname, fname, org, pwd, rname in default_users:
        if not db.query(UserModel).filter(UserModel.email == email).first():
            db.add(UserModel(
                email=email,
                username=uname,
                full_name=fname,
                organization=org,
                password_hash=hash_password(pwd),
                role_id=role_objs[rname].id,
            ))
    db.commit()


def _seed_algorithms_and_requirements(db):
    algs = [
        ("RSA-2048", "Classical RSA", "digital_signature", False, "Classical 112-bit", 112, "FIPS 186-5 (Quantum-Vulnerable)", "NIST SP 800-57 / IR 8547", 270, 1190, 256, "Integer Factorization", "Mature (Legacy)", True, "cryptography 50.0.2"),
        ("RSA-3072", "Classical RSA", "digital_signature", False, "Classical 128-bit", 128, "FIPS 186-5 (Quantum-Vulnerable)", "NIST SP 800-57 / IR 8547", 398, 1766, 384, "Integer Factorization", "Mature (Legacy)", True, "cryptography 50.0.2"),
        ("ECDSA P-256", "Classical ECC", "digital_signature", False, "Classical 128-bit", 128, "FIPS 186-5 (Quantum-Vulnerable)", "NIST FIPS 186-5 / IR 8547", 65, 32, 64, "Elliptic Curve Discrete Log (ECDLP)", "Mature (Legacy)", True, "cryptography 50.0.2"),
        ("ECDSA P-384", "Classical ECC", "digital_signature", False, "Classical 192-bit", 192, "FIPS 186-5 (Quantum-Vulnerable)", "NIST FIPS 186-5 / IR 8547", 97, 48, 96, "Elliptic Curve Discrete Log (ECDLP)", "Mature (Legacy)", True, "cryptography 50.0.2"),
        ("Ed25519", "Classical EdDSA", "digital_signature", False, "Classical 128-bit", 128, "RFC 8032 / FIPS 186-5 (Quantum-Vulnerable)", "RFC 8032", 32, 32, 64, "Curve25519 Discrete Log", "Mature (Legacy)", True, "cryptography 50.0.2"),
        ("ML-DSA-44", "Module-Lattice", "digital_signature", True, "NIST Category 2", 128, "Final Standard (2024-08-13)", "NIST FIPS 204", 1312, 2560, 2420, "Module-LWE & Module-SIS", "Standardized / Emerging Ecosystem", True, "cryptography 50.0.2 (OpenSSL)"),
        ("ML-DSA-65", "Module-Lattice", "digital_signature", True, "NIST Category 3", 192, "Final Standard (2024-08-13)", "NIST FIPS 204", 1952, 4032, 3309, "Module-LWE & Module-SIS", "Standardized / Emerging Ecosystem", True, "cryptography 50.0.2 (OpenSSL)"),
        ("ML-DSA-87", "Module-Lattice", "digital_signature", True, "NIST Category 5", 256, "Final Standard (2024-08-13)", "NIST FIPS 204", 2592, 4896, 4627, "Module-LWE & Module-SIS", "Standardized / Emerging Ecosystem", True, "cryptography 50.0.2 (OpenSSL)"),
        ("SLH-DSA-SHA2-128s", "Stateless Hash-Based", "digital_signature", True, "NIST Category 1", 128, "Final Standard (2024-08-13)", "NIST FIPS 205", 32, 64, 7856, "Hash Function Preimage/Collision Resistance", "Standardized / Specialized Use", False, "Not in cryptography 50.0.2"),
        ("X25519", "Classical ECDH", "key_establishment", False, "Classical 128-bit", 128, "RFC 7748 (Quantum-Vulnerable)", "RFC 7748", 32, 32, 32, "Curve25519 ECDLP", "Mature (Legacy)", True, "cryptography 50.0.2"),
        ("ML-KEM-512", "Module-Lattice KEM", "key_establishment", True, "NIST Category 1", 128, "Final Standard (2024-08-13)", "NIST FIPS 203", 800, 1632, 768, "Module-LWE", "Standardized / Production Hybrid TLS", True, "cryptography 50.0.2 (OpenSSL)"),
        ("ML-KEM-768", "Module-Lattice KEM", "key_establishment", True, "NIST Category 3", 192, "Final Standard (2024-08-13)", "NIST FIPS 203", 1184, 2400, 1088, "Module-LWE", "Standardized / Production Hybrid TLS", True, "cryptography 50.0.2 (OpenSSL)"),
        ("ML-KEM-1024", "Module-Lattice KEM", "key_establishment", True, "NIST Category 5", 256, "Final Standard (2024-08-13)", "NIST FIPS 203", 1568, 3168, 1568, "Module-LWE", "Standardized / Emerging", True, "cryptography 50.0.2 (OpenSSL)"),
    ]
    for row in algs:
        if not db.query(PqcAlgorithmModel).filter(PqcAlgorithmModel.name == row[0]).first():
            db.add(PqcAlgorithmModel(
                name=row[0], family=row[1], cryptographic_function=row[2], is_post_quantum=row[3],
                nist_security_category=row[4], classical_equivalent_bits=row[5], standardization_status=row[6],
                standard_reference=row[7], public_key_bytes=row[8], private_key_bytes=row[9],
                signature_or_ciphertext_bytes=row[10], security_assumption=row[11],
                implementation_maturity=row[12], local_library_supported=row[13], local_library_note=row[14],
            ))
    db.commit()

    for uc_name, prof in USE_CASE_PROFILES.items():
        if not db.query(ApplicationRequirementModel).filter(ApplicationRequirementModel.use_case_name == uc_name).first():
            db.add(ApplicationRequirementModel(
                use_case_name=uc_name,
                required_function=prof["required_function"],
                recommended_category=prof["recommended_category"],
                size_sensitivity=prof["size_sensitivity"],
                latency_sensitivity=prof["latency_sensitivity"],
                protocol_constraints=prof["protocol_constraints"],
                hsm_dependency=prof["hsm_dependency"],
                ecosystem_maturity=prof["ecosystem_maturity"],
                migration_complexity=prof["migration_complexity"],
                preferred_pqc_algorithms_json=json.dumps(prof["preferred_pqc"]),
                hybrid_guidance=prof["hybrid_guidance"],
            ))
    db.commit()


def _seed_evidence_from_excel(db):
    if db.query(BenchmarkEvidenceModel).count() > 0:
        return
    xlsx_path = ROOT_DIR / "resource" / "QuantumShield_Full_Dataset_Reviewed_Expanded.xlsx"
    if not xlsx_path.exists():
        return

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)

    # T3_Cryptographic_perfor
    if "T3_Cryptographic_perfor" in wb.sheetnames:
        ws = wb["T3_Cryptographic_perfor"]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[1:]:
            if not r or not r[0]:
                continue
            alg = str(r[0]).strip()
            op_raw = str(r[1] or "").lower()
            func = "key_establishment" if ("kem" in alg.lower() or "encaps" in op_raw or "x25519" in alg.lower()) else "digital_signature"
            hw = str(r[7] or "Not reported")
            src = str(r[10] or "QuantumShield Reviewed Dataset")
            unit = str(r[6] or "ms")

            def _to_float(v):
                try:
                    return float(v)
                except Exception:
                    return None

            for op_name, val in [("keygen", _to_float(r[2])), ("sign" if func == "digital_signature" else "encaps", _to_float(r[3])), ("verify" if func == "digital_signature" else "decaps", _to_float(r[4]))]:
                if val is not None:
                    db.add(BenchmarkEvidenceModel(
                        source_title=src,
                        author_or_org="Published Benchmark (Reviewed Dataset T3)",
                        publication_year=2024,
                        table_or_section="T3_Cryptographic_perfor",
                        algorithm=alg,
                        parameter_set=alg,
                        cryptographic_function=func,
                        operation=op_name,
                        measurement_value=val,
                        unit=unit,
                        hardware=hw,
                        methodology=f"Test runs: {r[8]}; {r[9] or ''}",
                        evidence_quality="High",
                        verification_status="Verified",
                    ))

    # T5_PKI_certificate_chai
    if "T5_PKI_certificate_chai" in wb.sheetnames:
        ws = wb["T5_PKI_certificate_chai"]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[1:]:
            if not r or not r[0]:
                continue
            alg = str(r[0]).strip()
            val_str = str(r[4] or "")
            try:
                val_num = float(val_str.split()[0].replace(",", ""))
            except Exception:
                val_num = None
            if val_num is not None:
                db.add(BenchmarkEvidenceModel(
                    source_title=str(r[10] or "pqc-pki-certpath"),
                    author_or_org="PKI CertPath Benchmark (Reviewed Dataset T5)",
                    publication_year=2024,
                    table_or_section="T5_PKI_certificate_chai",
                    algorithm=alg,
                    parameter_set=f"{r[2]} ({r[3]})",
                    cryptographic_function="certificate_chain",
                    operation="chain_validation",
                    measurement_value=val_num,
                    unit="microseconds",
                    hardware=str(r[9] or "Java / BouncyCastle"),
                    library=str(r[9] or "Java / BouncyCastle"),
                    methodology=f"Warmup: {r[6]}, Iterations: {r[7]}, Revocation: {r[8]}",
                    evidence_quality="High",
                    verification_status="Verified",
                ))
    db.commit()


def _seed_ml_dataset_and_model(db):
    csv_path = SEED_DATA_DIR / "ml_migration_training_data.csv"
    if not csv_path.exists():
        rows = []
        scenarios = [
            # Immediate
            ("RSA-1024", 1024, "digital_signature", "Certificate Authority (CA)", "Critical", 15, "Critical", "Medium", "High", 90, "Immediate"),
            ("RSA-2048", 2048, "digital_signature", "Certificate Authority (CA)", "Critical", 15, "Critical", "Medium", "High", 120, "Immediate"),
            ("RSA-2048", 2048, "digital_signature", "TLS/HTTPS Server Authentication", "Critical", 10, "Critical", "High", "Medium", -5, "Immediate"),
            ("ECDSA P-256", 256, "digital_signature", "Enterprise PKI", "Critical", 12, "Critical", "Medium", "High", 45, "Immediate"),
            ("RSA-2048", 2048, "digital_signature", "Code Signing", "Critical", 15, "Critical", "High", "Medium", 180, "Immediate"),
            # High Priority
            ("RSA-2048", 2048, "digital_signature", "TLS/HTTPS Server Authentication", "High", 5, "High", "High", "Medium", 200, "High Priority"),
            ("ECDSA P-256", 256, "digital_signature", "VPN / Secure Communication", "High", 7, "High", "High", "Medium", 300, "High Priority"),
            ("RSA-3072", 3072, "digital_signature", "Document Signing", "High", 8, "High", "Medium", "Medium", 400, "High Priority"),
            ("X25519", 256, "key_establishment", "TLS/HTTPS Server Authentication", "High", 5, "High", "High", "Low", 250, "High Priority"),
            ("ECDSA P-384", 384, "digital_signature", "TLS Client Authentication", "High", 6, "High", "Medium", "High", 365, "High Priority"),
            # Planned
            ("ECDSA P-256", 256, "digital_signature", "IoT Device Identity", "Medium", 3, "Medium", "Low", "High", 700, "Planned"),
            ("RSA-2048", 2048, "digital_signature", "Email Security / S/MIME", "Medium", 2, "Medium", "Medium", "Medium", 500, "Planned"),
            ("Ed25519", 256, "digital_signature", "TLS Client Authentication", "Low", 2, "Medium", "Medium", "Medium", 600, "Planned"),
            ("RSA-4096", 4096, "digital_signature", "Document Signing", "Medium", 3, "Low", "Medium", "Low", 900, "Planned"),
            ("X25519", 256, "key_establishment", "IoT Device Identity", "Low", 2, "Low", "Low", "High", 800, "Planned"),
            # Monitor
            ("ML-DSA-44", 1312, "digital_signature", "TLS/HTTPS Server Authentication", "High", 5, "High", "High", "Low", 365, "Monitor"),
            ("ML-DSA-65", 1952, "digital_signature", "Certificate Authority (CA)", "Critical", 15, "Critical", "High", "Low", 1800, "Monitor"),
            ("ML-DSA-87", 2592, "digital_signature", "Code Signing", "Critical", 10, "Critical", "High", "Low", 730, "Monitor"),
            ("ML-KEM-768", 1184, "key_establishment", "TLS/HTTPS Server Authentication", "High", 10, "High", "High", "Low", 365, "Monitor"),
            ("ML-KEM-1024", 1568, "key_establishment", "VPN / Secure Communication", "Critical", 10, "Critical", "High", "Low", 365, "Monitor"),
        ]
        # Expand deterministically with variations in lifetime and expiry
        for rep in range(6):
            for s in scenarios:
                r_list = list(s)
                r_list[5] = max(1, r_list[5] + (rep % 3))
                r_list[9] = r_list[9] + (rep * 15)
                rows.append(r_list)

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "algorithm", "key_size", "cryptographic_function", "use_case",
                "data_sensitivity", "confidentiality_lifetime_years", "system_criticality",
                "pqc_compatibility", "migration_complexity", "days_until_expiry", "migration_priority",
            ])
            writer.writerows(rows)

    if db.query(MLModelRecord).count() == 0:
        res = train_priority_model(csv_path.read_bytes(), csv_path.name, model_name="QuantumShield Baseline RF Predictor")
        db.add(MLModelRecord(
            model_name=res["model_name"],
            algorithm_type=res["algorithm_type"],
            dataset_filename=res["dataset_filename"],
            dataset_rows=res["dataset_rows"],
            accuracy=res["accuracy"],
            precision_macro=res["precision_macro"],
            recall_macro=res["recall_macro"],
            f1_macro=res["f1_macro"],
            cv_f1_mean=res["cv_f1_mean"],
            metrics_json=json.dumps(res["metrics"]),
            feature_importance_json=json.dumps(res["feature_importance"]),
            model_file_path=res["model_file_path"],
            is_active=True,
        ))
        db.commit()


def _seed_settings(db):
    defaults = [
        ("platform_name", "QuantumShield", "Platform display name"),
        ("crl_ocsp_checking_enabled", "false", "Whether online CRL/OCSP revocation checking is enabled"),
        ("max_upload_size_mb", "10", "Maximum PKI artifact upload size in MB"),
        ("ml_decision_support_enabled", "true", "Enable optional ML migration priority predictor"),
    ]
    for k, v, d in defaults:
        if not db.query(SystemSettingModel).filter(SystemSettingModel.key == k).first():
            db.add(SystemSettingModel(key=k, value=v, description=d))
    db.commit()


def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _seed_roles_and_users(db)
        _seed_algorithms_and_requirements(db)
        _seed_evidence_from_excel(db)
        _generate_sample_certificates(db)
        _seed_ml_dataset_and_model(db)
        _seed_settings(db)
        print("[OK] QuantumShield database seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
