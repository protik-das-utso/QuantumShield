import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assessment_engine.rules import run_rule_based_assessment
from app.core.security import check_rate_limit, get_current_user
from app.database import get_db
from app.ml_engine.predictor import predict_migration_priority
from app.models import (
    AssessmentHistoryModel,
    AuditLogModel,
    CertificateChainModel,
    CertificateModel,
    DetectedAlgorithmModel,
    MLModelRecord,
    MigrationRecommendationModel,
    MigrationRoadmapModel,
    RiskFindingModel,
    SecurityAssessmentModel,
    UploadedArtifactModel,
    UserModel,
)
from app.recommendation_engine.recommender import (
    generate_migration_recommendations,
    generate_six_phase_roadmap,
)

router = APIRouter(prefix="/api", tags=["Assessments & Recommendations"])


class CreateAssessmentRequest(BaseModel):
    artifact_id: int
    use_case: str = Field("TLS/HTTPS Server Authentication")
    confidentiality_lifetime_years: int = Field(5, ge=1, le=50)
    dependency_criticality: str = Field("High")
    data_sensitivity: str = Field("High")
    pqc_compatibility: str = Field("Medium")
    migration_complexity: str = Field("Medium")


@router.post("/assessments")
def create_assessment(
    req: CreateAssessmentRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    check_rate_limit(request)
    artifact = db.query(UploadedArtifactModel).filter(UploadedArtifactModel.id == req.artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")
    if current_user.role and current_user.role.name == "Standard User" and artifact.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to this artifact")

    parsed = json.loads(artifact.parsed_summary_json) if artifact.parsed_summary_json else {}
    # Restore datetime objects for certificates
    certs_db = db.query(CertificateModel).filter(CertificateModel.artifact_id == artifact.id).all()
    parsed_certs = []
    for c in certs_db:
        parsed_certs.append({
            "common_name": c.common_name,
            "valid_from": c.valid_from,
            "valid_to": c.valid_to,
            "is_ca": c.is_ca,
            "is_self_signed": c.is_self_signed,
            "key_usage": json.loads(c.key_usage_json) if c.key_usage_json else {},
            "public_key_algorithm": c.public_key_algorithm,
            "public_key_size": c.public_key_size,
            "signature_algorithm": c.signature_algorithm,
        })
    parsed["certificates"] = parsed_certs

    chain_db = db.query(CertificateChainModel).filter(CertificateChainModel.artifact_id == artifact.id).first()
    chain_dict = (
        {
            "missing_intermediate": chain_db.missing_intermediate,
            "path_validation_status": chain_db.path_validation_status,
        }
        if chain_db
        else None
    )

    algs_db = db.query(DetectedAlgorithmModel).filter(DetectedAlgorithmModel.artifact_id == artifact.id).all()
    detected_list = [
        {
            "algorithm_name": a.algorithm_name,
            "cryptographic_function": a.cryptographic_function,
            "parameter_set": a.parameter_set,
            "key_size": a.key_size,
            "security_classification": a.security_classification,
            "standardization_status": a.standardization_status,
            "quantum_vulnerability": a.quantum_vulnerability,
        }
        for a in algs_db
    ]

    result = run_rule_based_assessment(
        parsed=parsed,
        detected_algorithms=detected_list,
        chain_result=chain_dict,
        use_case=req.use_case,
        confidentiality_lifetime_years=req.confidentiality_lifetime_years,
        dependency_criticality=req.dependency_criticality,
    )

    # Optional ML decision-support prediction
    active_ml = db.query(MLModelRecord).filter(MLModelRecord.is_active == True).order_by(MLModelRecord.id.desc()).first()
    primary_alg = next((a for a in detected_list if a["cryptographic_function"] != "hash_function"), detected_list[0] if detected_list else None)
    days_until_expiry = 365
    if certs_db:
        vt = certs_db[0].valid_to
        if vt.tzinfo is None:
            vt = vt.replace(tzinfo=timezone.utc)
        days_until_expiry = (vt - datetime.now(timezone.utc)).days

    ml_output = predict_migration_priority(
        model_file_path=active_ml.model_file_path if active_ml else None,
        features={
            "algorithm": primary_alg["algorithm_name"] if primary_alg else "RSA-2048",
            "key_size": (primary_alg.get("key_size") or 2048) if primary_alg else 2048,
            "cryptographic_function": primary_alg["cryptographic_function"] if primary_alg else "digital_signature",
            "use_case": req.use_case,
            "data_sensitivity": req.data_sensitivity,
            "confidentiality_lifetime_years": req.confidentiality_lifetime_years,
            "system_criticality": req.dependency_criticality,
            "pqc_compatibility": req.pqc_compatibility,
            "migration_complexity": req.migration_complexity,
            "days_until_expiry": days_until_expiry,
        },
        rule_based_priority=result["migration_priority"],
    )

    assessment_code = f"QS-ASM-{uuid.uuid4().hex[:8].upper()}"
    assessment = SecurityAssessmentModel(
        assessment_code=assessment_code,
        owner_id=current_user.id,
        artifact_id=artifact.id,
        use_case=req.use_case,
        confidentiality_lifetime_years=req.confidentiality_lifetime_years,
        dependency_criticality=req.dependency_criticality,
        overall_risk_level=result["overall_risk_level"],
        app_assessment_score=result["app_assessment_score"],
        score_methodology_note=result["score_methodology_note"],
        quantum_vulnerable_count=result["quantum_vulnerable_count"],
        migration_priority=result["migration_priority"],
        ml_predicted_priority=ml_output.get("predicted_priority"),
        ml_confidence_json=json.dumps(ml_output),
        summary_text=result["summary_text"],
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)

    for f in result["findings"]:
        db.add(RiskFindingModel(assessment_id=assessment.id, **f))

    recs = generate_migration_recommendations(
        detected_list, result, req.use_case, req.confidentiality_lifetime_years
    )
    for r in recs:
        db.add(MigrationRecommendationModel(assessment_id=assessment.id, **r))

    roadmap_data = generate_six_phase_roadmap(req.use_case, result["migration_priority"], detected_list)
    db.add(MigrationRoadmapModel(
        assessment_id=assessment.id,
        roadmap_title=roadmap_data["roadmap_title"],
        phases_json=json.dumps(roadmap_data["phases"]),
    ))

    db.add(AssessmentHistoryModel(
        assessment_id=assessment.id,
        event_type="ANALYZED",
        summary=f"Completed assessment {assessment_code} ({result['overall_risk_level']} risk, {result['migration_priority']})",
        actor_username=current_user.username,
    ))
    db.add(AuditLogModel(
        user_id=current_user.id,
        username=current_user.username,
        action="ASSESSMENT_CREATED",
        resource_type="assessment",
        resource_id=str(assessment.id),
        details=assessment_code,
        ip_address=request.client.host if request.client else None,
    ))
    db.commit()

    return get_assessment_detail(assessment.id, db, current_user)


@router.get("/assessments")
def list_assessments(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    q = db.query(SecurityAssessmentModel)
    if current_user.role and current_user.role.name == "Standard User":
        q = q.filter(SecurityAssessmentModel.owner_id == current_user.id)
    items = q.order_by(SecurityAssessmentModel.id.desc()).all()
    return [
        {
            "id": a.id,
            "assessment_code": a.assessment_code,
            "artifact_id": a.artifact_id,
            "artifact_filename": a.artifact.original_filename if a.artifact else None,
            "use_case": a.use_case,
            "overall_risk_level": a.overall_risk_level,
            "app_assessment_score": a.app_assessment_score,
            "quantum_vulnerable_count": a.quantum_vulnerable_count,
            "migration_priority": a.migration_priority,
            "ml_predicted_priority": a.ml_predicted_priority,
            "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in items
    ]


@router.get("/assessments/{assessment_id}")
def get_assessment_detail(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    a = db.query(SecurityAssessmentModel).filter(SecurityAssessmentModel.id == assessment_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Assessment not found")
    if current_user.role and current_user.role.name == "Standard User" and a.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    findings = db.query(RiskFindingModel).filter(RiskFindingModel.assessment_id == a.id).all()
    recs = db.query(MigrationRecommendationModel).filter(MigrationRecommendationModel.assessment_id == a.id).all()
    roadmap = db.query(MigrationRoadmapModel).filter(MigrationRoadmapModel.assessment_id == a.id).first()
    algs = db.query(DetectedAlgorithmModel).filter(DetectedAlgorithmModel.artifact_id == a.artifact_id).all()
    certs = db.query(CertificateModel).filter(CertificateModel.artifact_id == a.artifact_id).all()
    history = db.query(AssessmentHistoryModel).filter(AssessmentHistoryModel.assessment_id == a.id).order_by(AssessmentHistoryModel.id.desc()).all()

    return {
        "id": a.id,
        "assessment_code": a.assessment_code,
        "artifact_id": a.artifact_id,
        "artifact_filename": a.artifact.original_filename if a.artifact else None,
        "use_case": a.use_case,
        "confidentiality_lifetime_years": a.confidentiality_lifetime_years,
        "dependency_criticality": a.dependency_criticality,
        "overall_risk_level": a.overall_risk_level,
        "app_assessment_score": a.app_assessment_score,
        "score_methodology_note": a.score_methodology_note,
        "quantum_vulnerable_count": a.quantum_vulnerable_count,
        "migration_priority": a.migration_priority,
        "ml_prediction": json.loads(a.ml_confidence_json) if a.ml_confidence_json else None,
        "summary_text": a.summary_text,
        "status": a.status,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "detected_algorithms": [
            {
                "id": alg.id,
                "algorithm_name": alg.algorithm_name,
                "cryptographic_function": alg.cryptographic_function,
                "parameter_set": alg.parameter_set,
                "key_size": alg.key_size,
                "security_classification": alg.security_classification,
                "standardization_status": alg.standardization_status,
                "quantum_vulnerability": alg.quantum_vulnerability,
                "identification_source": alg.identification_source,
            }
            for alg in algs
        ],
        "certificates": [
            {
                "id": c.id,
                "common_name": c.common_name,
                "public_key_algorithm": c.public_key_algorithm,
                "public_key_size": c.public_key_size,
                "signature_algorithm": c.signature_algorithm,
                "valid_to": c.valid_to.isoformat(),
                "cert_size_bytes": c.cert_size_bytes,
                "chain_position": c.chain_position,
            }
            for c in certs
        ],
        "findings": [
            {
                "id": f.id,
                "rule_id": f.rule_id,
                "title": f.title,
                "category": f.category,
                "risk_level": f.risk_level,
                "detected_value": f.detected_value,
                "simple_explanation": f.simple_explanation,
                "technical_explanation": f.technical_explanation,
                "security_impact": f.security_impact,
                "evidence_reference": f.evidence_reference,
                "recommended_action": f.recommended_action,
            }
            for f in findings
        ],
        "recommendations": [
            {
                "id": r.id,
                "recommended_action": r.recommended_action,
                "reason": r.reason,
                "priority": r.priority,
                "relevant_algorithm": r.relevant_algorithm,
                "proposed_alternative": r.proposed_alternative,
                "expected_challenges": r.expected_challenges,
                "implementation_considerations": r.implementation_considerations,
                "supporting_source_or_rule": r.supporting_source_or_rule,
                "confidence_level": r.confidence_level,
            }
            for r in recs
        ],
        "roadmap": (
            {
                "roadmap_title": roadmap.roadmap_title,
                "phases": json.loads(roadmap.phases_json),
            }
            if roadmap
            else None
        ),
        "history": [
            {
                "event_type": h.event_type,
                "summary": h.summary,
                "actor": h.actor_username,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in history
        ],
    }


@router.get("/assessments/{assessment_id}/findings")
def get_assessment_findings(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    detail = get_assessment_detail(assessment_id, db, current_user)
    return detail["findings"]


@router.get("/roadmaps/{assessment_id}")
def get_assessment_roadmap(
    assessment_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    detail = get_assessment_detail(assessment_id, db, current_user)
    return detail["roadmap"]


@router.get("/recommendations")
def list_recommendations(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    q = db.query(MigrationRecommendationModel).join(SecurityAssessmentModel)
    if current_user.role and current_user.role.name == "Standard User":
        q = q.filter(SecurityAssessmentModel.owner_id == current_user.id)
    recs = q.order_by(MigrationRecommendationModel.id.desc()).all()
    return [
        {
            "id": r.id,
            "assessment_id": r.assessment_id,
            "assessment_code": r.assessment.assessment_code if r.assessment else None,
            "recommended_action": r.recommended_action,
            "reason": r.reason,
            "priority": r.priority,
            "relevant_algorithm": r.relevant_algorithm,
            "proposed_alternative": r.proposed_alternative,
            "expected_challenges": r.expected_challenges,
            "implementation_considerations": r.implementation_considerations,
            "supporting_source_or_rule": r.supporting_source_or_rule,
            "confidence_level": r.confidence_level,
        }
        for r in recs
    ]


@router.get("/recommendations/{rec_id}")
def get_recommendation(
    rec_id: int,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    r = db.query(MigrationRecommendationModel).filter(MigrationRecommendationModel.id == rec_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return {
        "id": r.id,
        "assessment_id": r.assessment_id,
        "recommended_action": r.recommended_action,
        "reason": r.reason,
        "priority": r.priority,
        "relevant_algorithm": r.relevant_algorithm,
        "proposed_alternative": r.proposed_alternative,
        "expected_challenges": r.expected_challenges,
        "implementation_considerations": r.implementation_considerations,
        "supporting_source_or_rule": r.supporting_source_or_rule,
        "confidence_level": r.confidence_level,
    }


@router.post("/recommendations/generate")
def regenerate_recommendations(
    req: CreateAssessmentRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    return create_assessment(req, request, db, current_user)
