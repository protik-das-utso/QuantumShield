from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey, Index
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


# ==============================================================================
# 1 & 2. ROLES & USERS (RBAC)
# ==============================================================================

class RoleModel(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), unique=True, nullable=False)  # Administrator, Researcher, Standard User
    description = Column(String(256), nullable=True)
    permissions_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    users = relationship("UserModel", back_populates="role")


class UserModel(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    username = Column(String(64), unique=True, index=True, nullable=False)
    full_name = Column(String(128), nullable=False)
    organization = Column(String(128), nullable=True)
    password_hash = Column(String(512), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    last_login_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    role = relationship("RoleModel", back_populates="users")
    artifacts = relationship("UploadedArtifactModel", back_populates="owner")
    assessments = relationship("SecurityAssessmentModel", back_populates="owner")
    audit_logs = relationship("AuditLogModel", back_populates="user")


# ==============================================================================
# EXISTING PKI LAB MODELS (Preserved for compatibility)
# ==============================================================================

class KeyPairModel(Base):
    __tablename__ = "key_pairs"

    id = Column(Integer, primary_key=True, index=True)
    alias = Column(String(128), unique=True, index=True, nullable=False)
    algorithm = Column(String(64), nullable=False)
    key_family = Column(String(32), nullable=False)
    public_key_pem = Column(Text, nullable=True)
    public_key_raw_b64 = Column(Text, nullable=True)
    private_key_path = Column(String(256), nullable=False)
    public_key_bytes_len = Column(Integer, nullable=False)
    private_key_bytes_len = Column(Integer, nullable=False)
    fingerprint_sha256 = Column(String(64), nullable=False)
    keygen_duration_ns = Column(Integer, nullable=False)
    keygen_duration_ms = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)
    notes = Column(Text, nullable=True)

    certificates = relationship("CertificateModel", back_populates="key_pair", cascade="all, delete-orphan")
    signatures = relationship("SignatureModel", back_populates="key_pair")


class CertificateAuthorityModel(Base):
    __tablename__ = "certificate_authorities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), unique=True, nullable=False)
    key_id = Column(Integer, ForeignKey("key_pairs.id"), nullable=False)
    certificate_pem = Column(Text, nullable=False)
    serial_number = Column(String(64), unique=True, nullable=False)
    subject_dn = Column(String(256), nullable=False)
    issuer_dn = Column(String(256), nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_to = Column(DateTime, nullable=False)
    crl_number = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    key_pair = relationship("KeyPairModel")
    issued_certificates = relationship("CertificateModel", back_populates="ca", cascade="all, delete-orphan")


# ==============================================================================
# 3, 4, 5, 6. ARTIFACTS, CERTIFICATES, CHAINS, DETECTED ALGORITHMS
# ==============================================================================

class UploadedArtifactModel(Base):
    __tablename__ = "uploaded_artifacts"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    original_filename = Column(String(256), nullable=False)
    stored_filename = Column(String(256), nullable=False)
    storage_path = Column(String(512), nullable=False)
    artifact_type = Column(String(64), nullable=False)  # x509_certificate, certificate_chain, public_key, csr
    file_extension = Column(String(16), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    parse_status = Column(String(32), default="PARSED")  # PARSED, ERROR
    parse_error = Column(Text, nullable=True)
    parsed_summary_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    owner = relationship("UserModel", back_populates="artifacts")
    certificates = relationship("CertificateModel", back_populates="artifact", cascade="all, delete-orphan")
    chains = relationship("CertificateChainModel", back_populates="artifact", cascade="all, delete-orphan")
    detected_algorithms = relationship("DetectedAlgorithmModel", back_populates="artifact", cascade="all, delete-orphan")
    assessments = relationship("SecurityAssessmentModel", back_populates="artifact", cascade="all, delete-orphan")


class CertificateChainModel(Base):
    __tablename__ = "certificate_chains"

    id = Column(Integer, primary_key=True, index=True)
    artifact_id = Column(Integer, ForeignKey("uploaded_artifacts.id"), nullable=True, index=True)
    chain_name = Column(String(256), nullable=False)
    chain_depth = Column(Integer, nullable=False, default=1)
    total_chain_size_bytes = Column(Integer, nullable=False, default=0)
    has_root = Column(Boolean, default=False)
    has_intermediate = Column(Boolean, default=False)
    has_leaf = Column(Boolean, default=True)
    missing_intermediate = Column(Boolean, default=False)
    is_ordered = Column(Boolean, default=False)
    path_validation_status = Column(String(64), default="PARSED_ONLY")  # VALID_TRUSTED, UNTRUSTED_ROOT, INCOMPLETE_CHAIN, EXPIRED_IN_CHAIN, PARSED_ONLY
    revocation_checked = Column(Boolean, default=False)
    revocation_note = Column(String(256), default="CRL and OCSP revocation status has not been checked.")
    chain_notes_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    artifact = relationship("UploadedArtifactModel", back_populates="chains")
    certificates = relationship("CertificateModel", back_populates="chain")


class CertificateModel(Base):
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True, index=True)
    # Existing issued-cert fields (made nullable so uploaded/parsed certs also use this table)
    ca_id = Column(Integer, ForeignKey("certificate_authorities.id"), nullable=True)
    key_id = Column(Integer, ForeignKey("key_pairs.id"), nullable=True)
    artifact_id = Column(Integer, ForeignKey("uploaded_artifacts.id"), nullable=True, index=True)
    chain_id = Column(Integer, ForeignKey("certificate_chains.id"), nullable=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    serial_number = Column(String(128), nullable=False, index=True)
    common_name = Column(String(256), nullable=False)
    subject_dn = Column(String(512), nullable=False)
    issuer_dn = Column(String(512), nullable=False)
    certificate_pem = Column(Text, nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_to = Column(DateTime, nullable=False)
    is_revoked = Column(Boolean, default=False)
    revoked_at = Column(DateTime, nullable=True)
    revocation_reason = Column(String(64), nullable=True)
    cert_size_bytes = Column(Integer, nullable=False)
    issuance_duration_ns = Column(Integer, nullable=False, default=0)
    issuance_duration_ms = Column(Float, nullable=False, default=0.0)
    fingerprint_sha256 = Column(String(64), nullable=False, index=True)

    # Extended X.509 parsed metadata
    version = Column(String(32), default="v3")
    signature_algorithm = Column(String(128), nullable=True)
    public_key_algorithm = Column(String(128), nullable=True)
    public_key_size = Column(Integer, nullable=True)
    curve_name = Column(String(64), nullable=True)
    san_json = Column(Text, nullable=True)
    key_usage_json = Column(Text, nullable=True)
    ext_key_usage_json = Column(Text, nullable=True)
    basic_constraints_json = Column(Text, nullable=True)
    extensions_json = Column(Text, nullable=True)
    is_ca = Column(Boolean, default=False)
    is_self_signed = Column(Boolean, default=False)
    chain_position = Column(String(32), nullable=True)  # leaf, intermediate, root

    created_at = Column(DateTime, default=utcnow)

    ca = relationship("CertificateAuthorityModel", back_populates="issued_certificates")
    key_pair = relationship("KeyPairModel", back_populates="certificates")
    artifact = relationship("UploadedArtifactModel", back_populates="certificates")
    chain = relationship("CertificateChainModel", back_populates="certificates")


class DetectedAlgorithmModel(Base):
    __tablename__ = "detected_algorithms"

    id = Column(Integer, primary_key=True, index=True)
    artifact_id = Column(Integer, ForeignKey("uploaded_artifacts.id"), nullable=False, index=True)
    certificate_id = Column(Integer, ForeignKey("certificates.id"), nullable=True)
    algorithm_name = Column(String(128), nullable=False, index=True)
    cryptographic_function = Column(String(64), nullable=False)  # digital_signature, key_establishment, hash_function
    parameter_set = Column(String(64), nullable=True)
    key_size = Column(Integer, nullable=True)
    security_classification = Column(String(64), nullable=False)  # Classical, Post-Quantum, Hybrid, Weak/Legacy
    standardization_status = Column(String(128), nullable=False)
    quantum_vulnerability = Column(String(64), nullable=False)  # Quantum-Vulnerable (Shor), Quantum-Resistant, Weak (Classical & Quantum)
    identification_source = Column(String(128), nullable=False)  # X.509 SPKI OID, Signature Algorithm OID, CSR SPKI
    detection_confidence = Column(String(32), default="HIGH")
    created_at = Column(DateTime, default=utcnow)

    artifact = relationship("UploadedArtifactModel", back_populates="detected_algorithms")


# ==============================================================================
# 7 & 8. SECURITY ASSESSMENTS & RISK FINDINGS
# ==============================================================================

class SecurityAssessmentModel(Base):
    __tablename__ = "security_assessments"

    id = Column(Integer, primary_key=True, index=True)
    assessment_code = Column(String(64), unique=True, index=True, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    artifact_id = Column(Integer, ForeignKey("uploaded_artifacts.id"), nullable=False, index=True)
    use_case = Column(String(64), nullable=False, default="TLS/HTTPS Server Authentication")
    confidentiality_lifetime_years = Column(Integer, default=5)
    dependency_criticality = Column(String(32), default="High")  # Critical, High, Medium, Low
    overall_risk_level = Column(String(32), nullable=False)  # Critical, High, Medium, Low
    app_assessment_score = Column(Float, nullable=False)  # Explicitly application-defined (0-100)
    score_methodology_note = Column(Text, nullable=False)
    quantum_vulnerable_count = Column(Integer, default=0)
    migration_priority = Column(String(32), nullable=False)  # Immediate, High Priority, Planned, Monitor
    ml_predicted_priority = Column(String(32), nullable=True)
    ml_confidence_json = Column(Text, nullable=True)
    summary_text = Column(Text, nullable=False)
    status = Column(String(32), default="COMPLETED")
    created_at = Column(DateTime, default=utcnow)

    owner = relationship("UserModel", back_populates="assessments")
    artifact = relationship("UploadedArtifactModel", back_populates="assessments")
    findings = relationship("RiskFindingModel", back_populates="assessment", cascade="all, delete-orphan")
    recommendations = relationship("MigrationRecommendationModel", back_populates="assessment", cascade="all, delete-orphan")
    roadmap = relationship("MigrationRoadmapModel", back_populates="assessment", uselist=False, cascade="all, delete-orphan")
    reports = relationship("GeneratedReportModel", back_populates="assessment", cascade="all, delete-orphan")
    history_entries = relationship("AssessmentHistoryModel", back_populates="assessment", cascade="all, delete-orphan")


class RiskFindingModel(Base):
    __tablename__ = "risk_findings"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("security_assessments.id"), nullable=False, index=True)
    rule_id = Column(String(64), nullable=False)
    title = Column(String(256), nullable=False)
    category = Column(String(64), nullable=False)  # Quantum Vulnerability, Key Strength, Validity, Configuration, Chain, Compatibility
    risk_level = Column(String(32), nullable=False)  # Critical, High, Medium, Low
    detected_value = Column(String(256), nullable=False)
    simple_explanation = Column(Text, nullable=False)
    technical_explanation = Column(Text, nullable=False)
    security_impact = Column(Text, nullable=False)
    evidence_reference = Column(String(256), nullable=False)
    recommended_action = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    assessment = relationship("SecurityAssessmentModel", back_populates="findings")


# ==============================================================================
# 9, 10, 11, 12. PQC ALGORITHMS, EVIDENCE, APP REQUIREMENTS, COMPATIBILITY
# ==============================================================================

class PqcAlgorithmModel(Base):
    __tablename__ = "pqc_algorithms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), unique=True, index=True, nullable=False)
    family = Column(String(64), nullable=False)  # Module-Lattice, Hash-Based, Classical RSA, Classical ECC
    cryptographic_function = Column(String(64), nullable=False)  # digital_signature, key_establishment
    is_post_quantum = Column(Boolean, nullable=False, default=True)
    nist_security_category = Column(String(64), nullable=False)
    classical_equivalent_bits = Column(Integer, nullable=True)
    standardization_status = Column(String(128), nullable=False)
    standard_reference = Column(String(128), nullable=False)
    public_key_bytes = Column(Integer, nullable=True)
    private_key_bytes = Column(Integer, nullable=True)
    signature_or_ciphertext_bytes = Column(Integer, nullable=True)
    security_assumption = Column(String(256), nullable=False)
    implementation_maturity = Column(String(64), nullable=False)
    local_library_supported = Column(Boolean, default=False)
    local_library_note = Column(String(256), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class BenchmarkEvidenceModel(Base):
    __tablename__ = "benchmark_evidence"

    id = Column(Integer, primary_key=True, index=True)
    source_title = Column(String(256), nullable=False)
    author_or_org = Column(String(128), nullable=False)
    publication_year = Column(Integer, nullable=True)
    doi_or_url = Column(String(512), nullable=True)
    table_or_section = Column(String(128), nullable=True)
    algorithm = Column(String(128), nullable=False, index=True)
    parameter_set = Column(String(64), nullable=True)
    cryptographic_function = Column(String(64), nullable=False)  # digital_signature, key_establishment, tls_handshake, certificate_chain
    operation = Column(String(64), nullable=False)  # keygen, sign, verify, encaps, decaps, handshake, chain_validation, size
    measurement_value = Column(Float, nullable=True)
    unit = Column(String(32), nullable=False)
    hardware = Column(String(256), nullable=True)
    operating_system = Column(String(128), nullable=True)
    library = Column(String(128), nullable=True)
    software_version = Column(String(64), nullable=True)
    methodology = Column(Text, nullable=True)
    evidence_quality = Column(String(32), default="High")  # High, Medium, Low
    verification_status = Column(String(32), default="Verified")  # Verified, User-Imported, Unverified
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class ApplicationRequirementModel(Base):
    __tablename__ = "application_requirements"

    id = Column(Integer, primary_key=True, index=True)
    use_case_name = Column(String(128), unique=True, nullable=False)
    required_function = Column(String(64), nullable=False)
    recommended_category = Column(String(128), nullable=False)
    size_sensitivity = Column(String(32), nullable=False)  # High, Medium, Low
    latency_sensitivity = Column(String(32), nullable=False)
    protocol_constraints = Column(Text, nullable=False)
    hsm_dependency = Column(String(32), nullable=False)
    ecosystem_maturity = Column(String(64), nullable=False)
    migration_complexity = Column(String(32), nullable=False)
    preferred_pqc_algorithms_json = Column(Text, nullable=False)
    hybrid_guidance = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class CompatibilityAssessmentModel(Base):
    __tablename__ = "compatibility_assessments"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("security_assessments.id"), nullable=True)
    use_case_name = Column(String(128), nullable=False)
    target_algorithm = Column(String(128), nullable=False)
    is_hybrid = Column(Boolean, default=False)
    hybrid_approach = Column(String(64), nullable=True)
    suitability_status = Column(String(32), nullable=False)  # Suitable, Conditional, Unsuitable
    protocol_support = Column(String(128), nullable=False)
    hsm_compatibility = Column(String(128), nullable=False)
    ecosystem_maturity = Column(String(64), nullable=False)
    migration_complexity = Column(String(32), nullable=False)
    rationale = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


# ==============================================================================
# 13, 14, 15, 16. MIGRATION RECOMMENDATIONS, ROADMAPS, REPORTS, HISTORY
# ==============================================================================

class MigrationRecommendationModel(Base):
    __tablename__ = "migration_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("security_assessments.id"), nullable=False, index=True)
    recommended_action = Column(String(256), nullable=False)
    reason = Column(Text, nullable=False)
    priority = Column(String(32), nullable=False)  # Immediate, High Priority, Planned, Monitor
    relevant_algorithm = Column(String(128), nullable=False)
    proposed_alternative = Column(String(128), nullable=False)
    expected_challenges = Column(Text, nullable=False)
    implementation_considerations = Column(Text, nullable=False)
    supporting_source_or_rule = Column(String(256), nullable=False)
    confidence_level = Column(String(32), default="High")
    created_at = Column(DateTime, default=utcnow)

    assessment = relationship("SecurityAssessmentModel", back_populates="recommendations")


class MigrationRoadmapModel(Base):
    __tablename__ = "migration_roadmaps"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("security_assessments.id"), unique=True, nullable=False)
    roadmap_title = Column(String(256), nullable=False)
    phases_json = Column(Text, nullable=False)  # 6-phase structured JSON
    created_at = Column(DateTime, default=utcnow)

    assessment = relationship("SecurityAssessmentModel", back_populates="roadmap")


class GeneratedReportModel(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("security_assessments.id"), nullable=False, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    report_code = Column(String(64), unique=True, nullable=False)
    filename = Column(String(256), nullable=False)
    file_path = Column(String(512), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    assessment = relationship("SecurityAssessmentModel", back_populates="reports")


class AssessmentHistoryModel(Base):
    __tablename__ = "assessment_history"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("security_assessments.id"), nullable=False, index=True)
    event_type = Column(String(64), nullable=False)  # CREATED, ANALYZED, REPORT_GENERATED, ML_PREDICTED
    summary = Column(String(512), nullable=False)
    actor_username = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    assessment = relationship("SecurityAssessmentModel", back_populates="history_entries")


# ==============================================================================
# 17, 18, 19. SYSTEM SETTINGS, AUDIT LOGS, TRUST ANCHORS (+ ML MODELS)
# ==============================================================================

class SystemSettingModel(Base):
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(128), unique=True, index=True, nullable=False)
    value = Column(Text, nullable=False)
    description = Column(String(256), nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    username = Column(String(64), nullable=True)
    action = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(64), nullable=True)
    resource_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("UserModel", back_populates="audit_logs")


class TrustAnchorModel(Base):
    __tablename__ = "trust_anchors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), unique=True, nullable=False)
    subject_dn = Column(String(512), nullable=False)
    fingerprint_sha256 = Column(String(64), unique=True, nullable=False)
    algorithm = Column(String(64), nullable=False)
    certificate_pem = Column(Text, nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_to = Column(DateTime, nullable=False)
    is_enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class MLModelRecord(Base):
    __tablename__ = "ml_models"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(128), nullable=False)
    algorithm_type = Column(String(64), default="RandomForestClassifier")
    dataset_filename = Column(String(256), nullable=False)
    dataset_rows = Column(Integer, nullable=False)
    accuracy = Column(Float, nullable=False)
    precision_macro = Column(Float, nullable=False)
    recall_macro = Column(Float, nullable=False)
    f1_macro = Column(Float, nullable=False)
    cv_f1_mean = Column(Float, nullable=True)
    metrics_json = Column(Text, nullable=False)
    feature_importance_json = Column(Text, nullable=False)
    model_file_path = Column(String(512), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


# ==============================================================================
# EXISTING LAB MODELS (Signatures, Attacks, Benchmarks, Experiments)
# ==============================================================================

class SignatureModel(Base):
    __tablename__ = "signatures"

    id = Column(Integer, primary_key=True, index=True)
    key_id = Column(Integer, ForeignKey("key_pairs.id"), nullable=True)
    algorithm = Column(String(64), nullable=False)
    document_name = Column(String(256), nullable=False)
    document_size_bytes = Column(Integer, nullable=False)
    document_hash_sha256 = Column(String(64), nullable=False)
    signature_bytes_b64 = Column(Text, nullable=False)
    signature_size_bytes = Column(Integer, nullable=False)
    signing_duration_ns = Column(Integer, nullable=False)
    signing_duration_ms = Column(Float, nullable=False)
    public_key_fingerprint = Column(String(64), nullable=False)
    verification_status = Column(String(32), default="UNVERIFIED")
    created_at = Column(DateTime, default=utcnow)

    key_pair = relationship("KeyPairModel", back_populates="signatures")


class AttackSimulationModel(Base):
    __tablename__ = "attack_simulations"

    id = Column(Integer, primary_key=True, index=True)
    test_id = Column(String(32), nullable=False)
    test_name = Column(String(128), nullable=False)
    algorithm = Column(String(64), nullable=False)
    target_description = Column(String(256), nullable=False)
    expected_result = Column(String(64), nullable=False)
    actual_result = Column(String(64), nullable=False)
    defense_passed = Column(Boolean, nullable=False)
    attack_status = Column(String(32), nullable=False)
    tamper_details = Column(Text, nullable=True)
    execution_duration_ns = Column(Integer, nullable=False)
    execution_duration_ms = Column(Float, nullable=False)
    timestamp = Column(DateTime, default=utcnow)


class BenchmarkSessionModel(Base):
    __tablename__ = "benchmark_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_code = Column(String(64), unique=True, index=True, nullable=False)
    name = Column(String(128), nullable=False)
    iterations = Column(Integer, nullable=False)
    warmup_runs = Column(Integer, nullable=False)
    payload_size_bytes = Column(Integer, nullable=False)
    cpu_model = Column(String(128), nullable=False)
    ram_gb = Column(Float, nullable=False)
    os_info = Column(String(128), nullable=False)
    python_version = Column(String(64), nullable=False)
    openssl_version = Column(String(128), nullable=False)
    crypto_library_version = Column(String(64), nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    metrics = relationship("BenchmarkMetricModel", back_populates="session", cascade="all, delete-orphan")


class BenchmarkMetricModel(Base):
    __tablename__ = "benchmark_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("benchmark_sessions.id"), nullable=False)
    algorithm = Column(String(64), nullable=False)
    operation = Column(String(64), nullable=False)

    mean_ns = Column(Float, nullable=False)
    median_ns = Column(Float, nullable=False)
    min_ns = Column(Float, nullable=False)
    max_ns = Column(Float, nullable=False)
    std_dev_ns = Column(Float, nullable=False)
    p95_ns = Column(Float, nullable=False)

    mean_ms = Column(Float, nullable=False)
    median_ms = Column(Float, nullable=False)
    min_ms = Column(Float, nullable=False)
    max_ms = Column(Float, nullable=False)
    std_dev_ms = Column(Float, nullable=False)
    p95_ms = Column(Float, nullable=False)

    public_key_bytes = Column(Integer, nullable=True)
    private_key_bytes = Column(Integer, nullable=True)
    signature_bytes = Column(Integer, nullable=True)
    certificate_bytes = Column(Integer, nullable=True)

    raw_durations_ns_json = Column(Text, nullable=True)

    session = relationship("BenchmarkSessionModel", back_populates="metrics")


class ExperimentModel(Base):
    __tablename__ = "experiments"

    id = Column(Integer, primary_key=True, index=True)
    experiment_code = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(256), nullable=False)
    description = Column(Text, nullable=True)
    algorithms_json = Column(Text, nullable=False)
    iterations = Column(Integer, nullable=False)
    payload_size_bytes = Column(Integer, nullable=False)
    status = Column(String(32), default="COMPLETED")
    system_specs_json = Column(Text, nullable=False)
    comparison_table_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)
