import json
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.ml_engine.predictor import (
    ML_DISCLAIMER,
    get_dataset_schema,
    predict_migration_priority,
    train_priority_model,
)
from app.models import AuditLogModel, MLModelRecord, UserModel

router = APIRouter(prefix="/api/ml", tags=["ML Migration Priority Predictor"])


class PredictPriorityRequest(BaseModel):
    algorithm: str = "RSA-2048"
    key_size: int = 2048
    cryptographic_function: str = "digital_signature"
    use_case: str = "TLS/HTTPS Server Authentication"
    data_sensitivity: str = "High"
    confidentiality_lifetime_years: int = Field(5, ge=0, le=50)
    system_criticality: str = "High"
    pqc_compatibility: str = "Medium"
    migration_complexity: str = "Medium"
    days_until_expiry: int = 180
    rule_based_priority: Optional[str] = None


@router.get("/schema")
def get_ml_schema():
    return {
        "schema": get_dataset_schema(),
        "disclaimer": ML_DISCLAIMER,
    }


@router.get("/status")
def get_ml_status(db: Session = Depends(get_db)):
    active = db.query(MLModelRecord).filter(MLModelRecord.is_active == True).order_by(MLModelRecord.id.desc()).first()
    if not active:
        return {
            "model_available": False,
            "message": "No trained ML model is currently active. Upload a verified CSV/Excel dataset to train.",
            "disclaimer": ML_DISCLAIMER,
        }
    return {
        "model_available": True,
        "id": active.id,
        "model_name": active.model_name,
        "algorithm_type": active.algorithm_type,
        "dataset_filename": active.dataset_filename,
        "dataset_rows": active.dataset_rows,
        "accuracy": active.accuracy,
        "precision_macro": active.precision_macro,
        "recall_macro": active.recall_macro,
        "f1_macro": active.f1_macro,
        "cv_f1_mean": active.cv_f1_mean,
        "metrics": json.loads(active.metrics_json),
        "feature_importance": json.loads(active.feature_importance_json),
        "created_at": active.created_at.isoformat() if active.created_at else None,
        "disclaimer": ML_DISCLAIMER,
    }


@router.post("/train")
async def train_ml_model(
    file: UploadFile = File(...),
    model_name: str = "QuantumShield RandomForest Predictor",
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_roles(["Administrator", "Researcher"])),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Dataset file is required")
    content = await file.read()
    try:
        res = train_priority_model(content, file.filename, model_name=model_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Deactivate previous models
    db.query(MLModelRecord).update({"is_active": False})

    record = MLModelRecord(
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
    )
    db.add(record)
    db.add(AuditLogModel(
        user_id=current_user.id,
        username=current_user.username,
        action="ML_MODEL_TRAINED",
        resource_type="ml_model",
        details=f"Trained on {res['dataset_filename']} ({res['dataset_rows']} rows, F1={res['f1_macro']})",
    ))
    db.commit()
    db.refresh(record)

    return get_ml_status(db)


@router.post("/predict")
def predict_priority(
    req: PredictPriorityRequest,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    active = db.query(MLModelRecord).filter(MLModelRecord.is_active == True).order_by(MLModelRecord.id.desc()).first()
    features = req.model_dump(exclude={"rule_based_priority"})
    return predict_migration_priority(
        model_file_path=active.model_file_path if active else None,
        features=features,
        rule_based_priority=req.rule_based_priority,
    )
