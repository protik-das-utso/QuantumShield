from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import (
    check_rate_limit,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models import AuditLogModel, RoleModel, UserModel

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: str = Field(..., pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    username: str = Field(..., min_length=3, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=128)
    organization: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    username_or_email: str
    password: str


def _user_dict(user: UserModel) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "organization": user.organization,
        "role": user.role.name if user.role else "Standard User",
        "is_active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request)
    if db.query(UserModel).filter((UserModel.email == req.email) | (UserModel.username == req.username)).first():
        raise HTTPException(status_code=400, detail="Email or username is already registered")

    std_role = db.query(RoleModel).filter(RoleModel.name == "Standard User").first()
    if not std_role:
        std_role = RoleModel(name="Standard User", description="Standard PKI assessment user")
        db.add(std_role)
        db.commit()
        db.refresh(std_role)

    user = UserModel(
        email=req.email,
        username=req.username,
        full_name=req.full_name,
        organization=req.organization,
        password_hash=hash_password(req.password),
        role_id=std_role.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    db.add(AuditLogModel(
        user_id=user.id,
        username=user.username,
        action="USER_REGISTERED",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    ))
    db.commit()

    token = create_access_token({"sub": str(user.id), "role": std_role.name})
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(user)}


@router.post("/login")
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(request)
    user = db.query(UserModel).filter(
        (UserModel.email == req.username_or_email) | (UserModel.username == req.username_or_email)
    ).first()

    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    user.last_login_at = datetime.now(timezone.utc)
    db.add(AuditLogModel(
        user_id=user.id,
        username=user.username,
        action="USER_LOGIN",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    ))
    db.commit()
    db.refresh(user)

    role_name = user.role.name if user.role else "Standard User"
    token = create_access_token({"sub": str(user.id), "role": role_name})
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(user)}


@router.post("/logout")
def logout(request: Request, current_user: UserModel = Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(AuditLogModel(
        user_id=current_user.id,
        username=current_user.username,
        action="USER_LOGOUT",
        resource_type="user",
        resource_id=str(current_user.id),
        ip_address=request.client.host if request.client else None,
    ))
    db.commit()
    return {"status": "logged_out"}


@router.get("/me")
def get_me(current_user: UserModel = Depends(get_current_user)):
    return _user_dict(current_user)
