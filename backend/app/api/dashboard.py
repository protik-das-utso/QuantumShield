from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_optional_user
from app.database import get_db
from app.models import (
    BenchmarkEvidenceModel,
    CertificateModel,
    DetectedAlgorithmModel,
    GeneratedReportModel,
    MigrationRecommendationModel,
    PqcAlgorithmModel,
    RiskFindingModel,
    SecurityAssessmentModel,
    UploadedArtifactModel,
    UserModel,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _scoped_assessments(db: Session, user: UserModel | None):
    q = db.query(SecurityAssessmentModel)
    if user and user.role and user.role.name == "Standard User":
        q = q.filter(SecurityAssessmentModel.owner_id == user.id)
    return q.all()


@router.get("/summary")
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: UserModel | None = Depends(get_optional_user),
):
    assessments = _scoped_assessments(db, current_user)
    assessment_ids = [a.id for a in assessments]

    if current_user and current_user.role and current_user.role.name == "Standard User":
        certs_count = db.query(CertificateModel).filter(CertificateModel.owner_id == current_user.id).count()
        artifacts_count = db.query(UploadedArtifactModel).filter(UploadedArtifactModel.owner_id == current_user.id).count()
    else:
        certs_count = db.query(CertificateModel).count()
        artifacts_count = db.query(UploadedArtifactModel).count()

    high_risk_findings = (
        db.query(RiskFindingModel)
        .filter(
            RiskFindingModel.assessment_id.in_(assessment_ids),
            RiskFindingModel.risk_level.in_(["Critical", "High"]),
        )
        .count()
        if assessment_ids
        else 0
    )
    recs_count = (
        db.query(MigrationRecommendationModel)
        .filter(MigrationRecommendationModel.assessment_id.in_(assessment_ids))
        .count()
        if assessment_ids
        else 0
    )

    qv_configs = sum(a.quantum_vulnerable_count for a in assessments)
    readiness_score = (
        round(sum(a.app_assessment_score for a in assessments) / len(assessments), 1)
        if assessments
        else None
    )

    return {
        "total_assessments": len(assessments),
        "total_artifacts": artifacts_count,
        "total_certificates_analyzed": certs_count,
        "quantum_vulnerable_configurations": qv_configs,
        "high_risk_findings": high_risk_findings,
        "pqc_migration_recommendations": recs_count,
        "migration_readiness_score": readiness_score,
        "has_data": len(assessments) > 0 or certs_count > 0,
    }


@router.get("/charts")
def get_dashboard_charts(
    db: Session = Depends(get_db),
    current_user: UserModel | None = Depends(get_optional_user),
):
    assessments = _scoped_assessments(db, current_user)
    artifact_ids = [a.artifact_id for a in assessments]

    algs = (
        db.query(DetectedAlgorithmModel)
        .filter(DetectedAlgorithmModel.artifact_id.in_(artifact_ids))
        .all()
        if artifact_ids
        else []
    )

    # 1. Classical vs Post-Quantum Algorithm Distribution
    class_counts = Counter(a.security_classification for a in algs)
    classical_vs_pqc = [{"name": k, "value": v} for k, v in class_counts.items()]

    # 2. Risk Level Distribution
    risk_counts = Counter(a.overall_risk_level for a in assessments)
    risk_distribution = [
        {"name": lvl, "value": risk_counts.get(lvl, 0)}
        for lvl in ["Critical", "High", "Medium", "Low"]
        if risk_counts.get(lvl, 0) > 0
    ]

    # 3. Algorithm Usage Breakdown
    alg_counts = Counter(a.algorithm_name for a in algs)
    algorithm_usage = [{"name": k, "count": v} for k, v in alg_counts.most_common(10)]

    # 4. PQC Migration Priority Distribution
    prio_counts = Counter(a.migration_priority for a in assessments)
    priority_distribution = [
        {"name": p, "value": prio_counts.get(p, 0)}
        for p in ["Immediate", "High Priority", "Planned", "Monitor"]
        if prio_counts.get(p, 0) > 0
    ]

    # 5. Assessment History Over Time
    history_by_day = Counter(a.created_at.strftime("%Y-%m-%d") for a in assessments if a.created_at)
    assessment_history = [{"date": d, "assessments": c} for d, c in sorted(history_by_day.items())]

    # 6. Classical vs PQC Signature Size Comparison (from PqcAlgorithmModel standards)
    sig_algs = (
        db.query(PqcAlgorithmModel)
        .filter(PqcAlgorithmModel.cryptographic_function == "digital_signature")
        .all()
    )
    signature_size_comparison = [
        {
            "algorithm": a.name,
            "public_key_bytes": a.public_key_bytes or 0,
            "signature_bytes": a.signature_or_ciphertext_bytes or 0,
            "is_post_quantum": a.is_post_quantum,
        }
        for a in sig_algs
        if a.public_key_bytes is not None
    ]

    # 7. Verified Performance Comparison (from BenchmarkEvidenceModel)
    perf_rows = (
        db.query(BenchmarkEvidenceModel)
        .filter(
            BenchmarkEvidenceModel.verification_status == "Verified",
            BenchmarkEvidenceModel.cryptographic_function == "digital_signature",
            BenchmarkEvidenceModel.operation.in_(["sign", "verify"]),
            BenchmarkEvidenceModel.measurement_value.isnot(None),
        )
        .all()
    )
    perf_map: dict[str, dict] = {}
    for row in perf_rows:
        entry = perf_map.setdefault(row.algorithm, {"algorithm": row.algorithm, "sign_ms": None, "verify_ms": None, "source": row.source_title})
        if row.operation == "sign" and entry["sign_ms"] is None:
            entry["sign_ms"] = row.measurement_value
        elif row.operation == "verify" and entry["verify_ms"] is None:
            entry["verify_ms"] = row.measurement_value

    return {
        "classical_vs_pqc": classical_vs_pqc,
        "risk_distribution": risk_distribution,
        "algorithm_usage": algorithm_usage,
        "priority_distribution": priority_distribution,
        "assessment_history": assessment_history,
        "signature_size_comparison": signature_size_comparison,
        "performance_comparison": list(perf_map.values()),
    }


@router.get("/activity")
def get_recent_activity(
    db: Session = Depends(get_db),
    current_user: UserModel | None = Depends(get_optional_user),
):
    is_std = bool(current_user and current_user.role and current_user.role.name == "Standard User")

    art_q = db.query(UploadedArtifactModel)
    ass_q = db.query(SecurityAssessmentModel)
    rep_q = db.query(GeneratedReportModel)
    if is_std:
        art_q = art_q.filter(UploadedArtifactModel.owner_id == current_user.id)
        ass_q = ass_q.filter(SecurityAssessmentModel.owner_id == current_user.id)
        rep_q = rep_q.filter(GeneratedReportModel.owner_id == current_user.id)

    recent_uploads = art_q.order_by(UploadedArtifactModel.id.desc()).limit(5).all()
    recent_assessments = ass_q.order_by(SecurityAssessmentModel.id.desc()).limit(5).all()
    recent_reports = rep_q.order_by(GeneratedReportModel.id.desc()).limit(5).all()

    assessment_ids = [a.id for a in recent_assessments]
    high_findings = (
        db.query(RiskFindingModel)
        .filter(
            RiskFindingModel.assessment_id.in_(assessment_ids),
            RiskFindingModel.risk_level.in_(["Critical", "High"]),
        )
        .order_by(RiskFindingModel.id.desc())
        .limit(5)
        .all()
        if assessment_ids
        else []
    )
    recent_recs = (
        db.query(MigrationRecommendationModel)
        .filter(MigrationRecommendationModel.assessment_id.in_(assessment_ids))
        .order_by(MigrationRecommendationModel.id.desc())
        .limit(5)
        .all()
        if assessment_ids
        else []
    )

    return {
        "recent_uploads": [
            {"id": u.id, "filename": u.original_filename, "type": u.artifact_type, "created_at": u.created_at.isoformat()}
            for u in recent_uploads
        ],
        "recent_assessments": [
            {
                "id": a.id,
                "code": a.assessment_code,
                "risk": a.overall_risk_level,
                "priority": a.migration_priority,
                "use_case": a.use_case,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_assessments
        ],
        "high_risk_findings": [
            {"id": f.id, "rule_id": f.rule_id, "title": f.title, "risk_level": f.risk_level}
            for f in high_findings
        ],
        "recent_reports": [
            {"id": r.id, "report_code": r.report_code, "filename": r.filename, "created_at": r.created_at.isoformat()}
            for r in recent_reports
        ],
        "recent_recommendations": [
            {"id": rec.id, "priority": rec.priority, "action": rec.recommended_action, "alternative": rec.proposed_alternative}
            for rec in recent_recs
        ],
    }
