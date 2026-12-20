from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.crypto_engine.parser import parse_pki_artifact
from app.database import get_db
from app.models import AuditLogModel, RoleModel, SystemSettingModel, TrustAnchorModel, UserModel

router = APIRouter(prefix="/api/admin", tags=["Administration & Governance"])


class RoleUpdateRequest(BaseModel):
    role_name: str
    is_active: bool = True


class SettingUpdateRequest(BaseModel):
    key: str
    value: str
    description: str | None = None


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_roles(["Administrator"])),
):
    users = db.query(UserModel).order_by(UserModel.id.asc()).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "organization": u.organization,
            "role": u.role.name if u.role else "Standard User",
            "is_active": u.is_active,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        }
        for u in users
    ]


@router.put("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    req: RoleUpdateRequest,
    db: Session = Depends(get_db),
    admin_user: UserModel = Depends(require_roles(["Administrator"])),
):
    u = db.query(UserModel).filter(UserModel.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    role = db.query(RoleModel).filter(RoleModel.name == req.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role name")

    u.role_id = role.id
    u.is_active = req.is_active
    db.add(AuditLogModel(
        user_id=admin_user.id,
        username=admin_user.username,
        action="USER_ROLE_UPDATED",
        resource_type="user",
        resource_id=str(user_id),
        details=f"Role={req.role_name}, active={req.is_active}",
    ))
    db.commit()
    return {"status": "updated", "user_id": user_id, "role": req.role_name, "is_active": req.is_active}


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_roles(["Administrator", "Researcher"])),
):
    logs = db.query(AuditLogModel).order_by(AuditLogModel.id.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": l.id,
            "username": l.username,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.get("/settings")
def list_settings(
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_roles(["Administrator", "Researcher"])),
):
    rows = db.query(SystemSettingModel).order_by(SystemSettingModel.key.asc()).all()
    return [{"key": r.key, "value": r.value, "description": r.description} for r in rows]


@router.put("/settings")
def upsert_setting(
    req: SettingUpdateRequest,
    db: Session = Depends(get_db),
    admin_user: UserModel = Depends(require_roles(["Administrator"])),
):
    row = db.query(SystemSettingModel).filter(SystemSettingModel.key == req.key).first()
    if row:
        row.value = req.value
        if req.description is not None:
            row.description = req.description
    else:
        row = SystemSettingModel(key=req.key, value=req.value, description=req.description)
        db.add(row)
    db.add(AuditLogModel(
        user_id=admin_user.id,
        username=admin_user.username,
        action="SETTING_UPDATED",
        resource_type="setting",
        resource_id=req.key,
    ))
    db.commit()
    return {"key": row.key, "value": row.value, "description": row.description}


@router.get("/trust-anchors")
def list_trust_anchors(db: Session = Depends(get_db)):
    rows = db.query(TrustAnchorModel).order_by(TrustAnchorModel.id.desc()).all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "subject_dn": t.subject_dn,
            "fingerprint_sha256": t.fingerprint_sha256,
            "algorithm": t.algorithm,
            "valid_from": t.valid_from.isoformat(),
            "valid_to": t.valid_to.isoformat(),
            "is_enabled": t.is_enabled,
        }
        for t in rows
    ]


@router.post("/trust-anchors")
async def add_trust_anchor(
    name: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: UserModel = Depends(require_roles(["Administrator", "Researcher"])),
):
    content = await file.read()
    try:
        parsed = parse_pki_artifact(content, file.filename or "anchor.pem")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    certs = parsed.get("certificates", [])
    if not certs:
        raise HTTPException(status_code=400, detail="Uploaded file does not contain an X.509 certificate")
    c = certs[0]
    if db.query(TrustAnchorModel).filter(TrustAnchorModel.fingerprint_sha256 == c["fingerprint_sha256"]).first():
        raise HTTPException(status_code=400, detail="Trust anchor already exists")

    anchor = TrustAnchorModel(
        name=name,
        subject_dn=c["subject_dn"],
        fingerprint_sha256=c["fingerprint_sha256"],
        algorithm=c["public_key_algorithm"],
        certificate_pem=c["certificate_pem"],
        valid_from=c["valid_from"],
        valid_to=c["valid_to"],
        is_enabled=True,
    )
    db.add(anchor)
    db.add(AuditLogModel(
        user_id=admin_user.id,
        username=admin_user.username,
        action="TRUST_ANCHOR_ADDED",
        resource_type="trust_anchor",
        details=name,
    ))
    db.commit()
    db.refresh(anchor)
    return {"id": anchor.id, "name": anchor.name, "fingerprint_sha256": anchor.fingerprint_sha256}


@router.delete("/trust-anchors/{anchor_id}")
def delete_trust_anchor(
    anchor_id: int,
    db: Session = Depends(get_db),
    _: UserModel = Depends(require_roles(["Administrator"])),
):
    t = db.query(TrustAnchorModel).filter(TrustAnchorModel.id == anchor_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Trust anchor not found")
    db.delete(t)
    db.commit()
    return {"status": "deleted"}
