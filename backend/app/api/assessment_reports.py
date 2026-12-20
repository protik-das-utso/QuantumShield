import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.assessment_engine.suitability import USE_CASE_PROFILES, evaluate_application_suitability
from app.config import REPORTS_DIR
from app.core.security import ensure_safe_path, get_current_user
from app.database import get_db
from app.models import (
    AssessmentHistoryModel,
    AuditLogModel,
    CertificateModel,
    DetectedAlgorithmModel,
    GeneratedReportModel,
    MigrationRecommendationModel,
    MigrationRoadmapModel,
    RiskFindingModel,
    SecurityAssessmentModel,
    UserModel,
)
from app.report_engine.assessment_pdf import generate_assessment_pdf_report

router = APIRouter(prefix="/api/reports", tags=["Assessment Reports"])


@router.post("/generate/{assessment_id}")
def generate_report_for_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    a = db.query(SecurityAssessmentModel).filter(SecurityAssessmentModel.id == assessment_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found")
    if current_user.role and current_user.role.name == "Standard User" and a.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    algs = db.query(DetectedAlgorithmModel).filter(DetectedAlgorithmModel.artifact_id == a.artifact_id).all()
    certs = db.query(CertificateModel).filter(CertificateModel.artifact_id == a.artifact_id).all()
    findings = db.query(RiskFindingModel).filter(RiskFindingModel.assessment_id == a.id).all()
    recs = db.query(MigrationRecommendationModel).filter(MigrationRecommendationModel.assessment_id == a.id).all()
    roadmap = db.query(MigrationRoadmapModel).filter(MigrationRoadmapModel.assessment_id == a.id).first()

    primary_alg = next((x.algorithm_name for x in algs if x.cryptographic_function != "hash_function"), "RSA-2048")
    suit = evaluate_application_suitability(a.use_case, primary_alg)
    profile = USE_CASE_PROFILES.get(a.use_case, {})

    report_code = f"QS-RPT-{uuid.uuid4().hex[:8].upper()}"
    filename = f"{report_code}_{a.assessment_code}.pdf"
    pdf_path = ensure_safe_path(REPORTS_DIR, filename)

    report_payload = {
        "assessment_code": a.assessment_code,
        "use_case": a.use_case,
        "overall_risk_level": a.overall_risk_level,
        "migration_priority": a.migration_priority,
        "app_assessment_score": a.app_assessment_score,
        "summary_text": a.summary_text,
        "artifact": {
            "original_filename": a.artifact.original_filename if a.artifact else "Unknown",
            "artifact_type": a.artifact.artifact_type if a.artifact else "Unknown",
            "file_size_bytes": a.artifact.file_size_bytes if a.artifact else 0,
            "sha256_hash": a.artifact.sha256_hash if a.artifact else "N/A",
        },
        "detected_algorithms": [
            {
                "algorithm_name": x.algorithm_name,
                "cryptographic_function": x.cryptographic_function,
                "security_classification": x.security_classification,
                "quantum_vulnerability": x.quantum_vulnerability,
                "standardization_status": x.standardization_status,
            }
            for x in algs
        ],
        "certificates": [
            {
                "common_name": c.common_name,
                "public_key_algorithm": c.public_key_algorithm,
                "public_key_size": c.public_key_size,
                "signature_algorithm": c.signature_algorithm,
                "valid_to": c.valid_to.isoformat(),
                "cert_size_bytes": c.cert_size_bytes,
            }
            for c in certs
        ],
        "findings": [
            {
                "rule_id": f.rule_id,
                "risk_level": f.risk_level,
                "title": f.title,
                "simple_explanation": f.simple_explanation,
                "recommended_action": f.recommended_action,
            }
            for f in findings
        ],
        "suitability": {
            "rationale": suit.get("rationale", ""),
            "hybrid_guidance": profile.get("hybrid_guidance", ""),
        },
        "recommendations": [
            {
                "priority": r.priority,
                "recommended_action": r.recommended_action,
                "proposed_alternative": r.proposed_alternative,
                "supporting_source_or_rule": r.supporting_source_or_rule,
            }
            for r in recs
        ],
        "roadmap": {
            "phases": json.loads(roadmap.phases_json) if roadmap else [],
        },
    }

    size_bytes = generate_assessment_pdf_report(report_payload, pdf_path)

    report = GeneratedReportModel(
        assessment_id=a.id,
        owner_id=current_user.id,
        report_code=report_code,
        filename=filename,
        file_path=str(pdf_path),
        file_size_bytes=size_bytes,
    )
    db.add(report)
    db.add(AssessmentHistoryModel(
        assessment_id=a.id,
        event_type="REPORT_GENERATED",
        summary=f"Generated PDF report {report_code}",
        actor_username=current_user.username,
    ))
    db.add(AuditLogModel(
        user_id=current_user.id,
        username=current_user.username,
        action="REPORT_GENERATED",
        resource_type="report",
        resource_id=report_code,
    ))
    db.commit()
    db.refresh(report)

    return {
        "id": report.id,
        "assessment_id": report.assessment_id,
        "report_code": report.report_code,
        "filename": report.filename,
        "file_size_bytes": report.file_size_bytes,
        "created_at": report.created_at.isoformat() if report.created_at else None,
    }


@router.get("")
def list_reports(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    q = db.query(GeneratedReportModel)
    if current_user.role and current_user.role.name == "Standard User":
        q = q.filter(GeneratedReportModel.owner_id == current_user.id)
    rows = q.order_by(GeneratedReportModel.id.desc()).all()
    return [
        {
            "id": r.id,
            "assessment_id": r.assessment_id,
            "assessment_code": r.assessment.assessment_code if r.assessment else None,
            "report_code": r.report_code,
            "filename": r.filename,
            "file_size_bytes": r.file_size_bytes,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.get("/{report_id}/download")
def download_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    r = db.query(GeneratedReportModel).filter(GeneratedReportModel.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    if current_user.role and current_user.role.name == "Standard User" and r.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    p = Path(r.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk")
    return FileResponse(path=str(p), filename=r.filename, media_type="application/pdf")
