import datetime
import io
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, mldsa, rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient

from app.main import app
from seed_quantumshield import run_seed

client = TestClient(app)


def _auth_headers(username: str = "admin@quantumshield.local", password: str = "Admin@QuantumShield1") -> dict:
    res = client.post("/api/auth/login", json={"username_or_email": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _make_cert_pem(key_type: str = "rsa", expired: bool = False) -> bytes:
    now = datetime.datetime.now(datetime.timezone.utc)
    if key_type == "rsa":
        priv = rsa.generate_private_key(65537, 2048)
    else:
        priv = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"test-{key_type}.quantumshield.local")])
    nb = now - datetime.timedelta(days=400 if expired else 5)
    na = now - datetime.timedelta(days=10) if expired else now + datetime.timedelta(days=365)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(nb)
        .not_valid_after(na)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(priv, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM)


def test_seed_and_auth_rbac():
    run_seed()
    # Unauthenticated protected route must fail
    r_unauth = client.get("/api/artifacts")
    assert r_unauth.status_code == 401

    # Register new user
    reg = client.post("/api/auth/register", json={
        "email": "pytest_user@quantumshield.local",
        "username": "pytest_user",
        "full_name": "Pytest User",
        "password": "StrongPassword123!",
    })
    assert reg.status_code in (201, 400)

    # Standard user cannot access admin users list
    std_headers = _auth_headers("user@quantumshield.local", "User@QuantumShield1")
    r_admin = client.get("/api/admin/users", headers=std_headers)
    assert r_admin.status_code == 403

    # Admin can access admin users list
    adm_headers = _auth_headers()
    r_admin_ok = client.get("/api/admin/users", headers=adm_headers)
    assert r_admin_ok.status_code == 200
    assert len(r_admin_ok.json()) >= 3


def test_artifact_upload_private_key_rejected_and_malformed():
    headers = _auth_headers()
    priv = rsa.generate_private_key(65537, 2048)
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    res = client.post(
        "/api/artifacts/upload",
        headers=headers,
        files={"file": ("secret_key.pem", io.BytesIO(priv_pem), "application/x-pem-file")},
    )
    assert res.status_code == 400
    assert "Private key material" in res.json()["detail"]

    res_bad = client.post(
        "/api/artifacts/upload",
        headers=headers,
        files={"file": ("bad.pem", io.BytesIO(b"not a cert"), "application/x-pem-file")},
    )
    assert res_bad.status_code == 400


def test_rsa_ecc_expired_chain_assessment_and_pdf_report():
    headers = _auth_headers()

    # 1. Valid RSA cert -> Assessment -> PDF Report
    rsa_pem = _make_cert_pem("rsa", expired=False)
    up_rsa = client.post(
        "/api/artifacts/upload",
        headers=headers,
        files={"file": ("valid_rsa.pem", io.BytesIO(rsa_pem), "application/x-pem-file")},
    )
    assert up_rsa.status_code == 200, up_rsa.text
    art_id = up_rsa.json()["id"]
    assert up_rsa.json()["detected_algorithms"][0]["algorithm_name"] == "RSA-2048"

    asm = client.post("/api/assessments", headers=headers, json={
        "artifact_id": art_id,
        "use_case": "TLS/HTTPS Server Authentication",
        "confidentiality_lifetime_years": 5,
        "dependency_criticality": "High",
    })
    assert asm.status_code == 200, asm.text
    asm_data = asm.json()
    assert asm_data["overall_risk_level"] in ("High", "Medium")
    assert len(asm_data["recommendations"]) >= 1
    assert len(asm_data["roadmap"]["phases"]) == 6

    rpt = client.post(f"/api/reports/generate/{asm_data['id']}", headers=headers)
    assert rpt.status_code == 200, rpt.text
    dl = client.get(f"/api/reports/{rpt.json()['id']}/download", headers=headers)
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF")

    # 2. Expired cert -> Critical risk
    exp_pem = _make_cert_pem("ec", expired=True)
    up_exp = client.post(
        "/api/artifacts/upload",
        headers=headers,
        files={"file": ("expired_ec.pem", io.BytesIO(exp_pem), "application/x-pem-file")},
    )
    assert up_exp.status_code == 200
    asm_exp = client.post("/api/assessments", headers=headers, json={
        "artifact_id": up_exp.json()["id"],
        "use_case": "TLS/HTTPS Server Authentication",
        "confidentiality_lifetime_years": 2,
        "dependency_criticality": "Medium",
    })
    assert asm_exp.status_code == 200
    assert asm_exp.json()["overall_risk_level"] == "Critical"
    assert asm_exp.json()["migration_priority"] == "Immediate"

    # 3. 3-tier chain from sample_certificates
    chain_path = Path(__file__).resolve().parent.parent.parent / "data" / "sample_certificates" / "three_tier_chain.pem"
    up_chain = client.post(
        "/api/artifacts/upload",
        headers=headers,
        files={"file": ("three_tier_chain.pem", io.BytesIO(chain_path.read_bytes()), "application/x-pem-file")},
    )
    assert up_chain.status_code == 200
    chain_info = up_chain.json()["chain"]
    assert chain_info["chain_depth"] == 3
    assert chain_info["revocation_checked"] is False
    assert "CRL and OCSP" in chain_info["revocation_note"]


def test_pqc_public_key_and_ml_predictor():
    headers = _auth_headers()
    # ML-DSA-44 public key upload
    priv = mldsa.MLDSA44PrivateKey.generate()
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    up_pqc = client.post(
        "/api/artifacts/upload",
        headers=headers,
        files={"file": ("mldsa44_pub.pem", io.BytesIO(pub_pem), "application/x-pem-file")},
    )
    assert up_pqc.status_code == 200, up_pqc.text
    assert up_pqc.json()["detected_algorithms"][0]["algorithm_name"] == "ML-DSA-44"

    # Algorithms comparison & suitability
    cmp_sig = client.get("/api/algorithms/compare?function=digital_signature")
    assert cmp_sig.status_code == 200
    suit_bad = client.get("/api/suitability?use_case=Document%20Signing&target_algorithm=ML-KEM-768")
    assert suit_bad.status_code == 200
    assert suit_bad.json()["suitability_status"] == "Unsuitable"

    # ML Status & Predict
    ml_st = client.get("/api/ml/status")
    assert ml_st.status_code == 200
    assert ml_st.json()["model_available"] is True
    assert ml_st.json()["accuracy"] >= 0.7

    pred = client.post("/api/ml/predict", headers=headers, json={
        "algorithm": "RSA-2048",
        "key_size": 2048,
        "cryptographic_function": "digital_signature",
        "use_case": "Certificate Authority (CA)",
        "data_sensitivity": "Critical",
        "confidentiality_lifetime_years": 15,
        "system_criticality": "Critical",
        "pqc_compatibility": "Medium",
        "migration_complexity": "High",
        "days_until_expiry": 100,
        "rule_based_priority": "Immediate",
    })
    assert pred.status_code == 200
    assert pred.json()["available"] is True
    assert pred.json()["predicted_priority"] in ("Immediate", "High Priority", "Planned", "Monitor")


def test_samples_and_ssrf_protection():
    headers = _auth_headers()
    samples = client.get("/api/artifacts/samples")
    assert samples.status_code == 200
    assert len(samples.json()) >= 3

    res = client.post("/api/artifacts/analyze-sample/valid_rsa_2048.pem", headers=headers)
    assert res.status_code == 200
    assert res.json()["detected_algorithms"][0]["algorithm_name"] == "RSA-2048"

    # SSRF check: localhost / private domain must be rejected
    ssrf = client.post("/api/artifacts/scan-domain", headers=headers, json={"hostname": "localhost", "port": 443})
    assert ssrf.status_code == 400
