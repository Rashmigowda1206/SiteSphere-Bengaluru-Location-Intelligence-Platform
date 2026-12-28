"""Authentication endpoints: register, login, logout, me."""
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, record_audit
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models import Role, User

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)
    organization: Optional[str] = Field(default=None, max_length=150)
    role: Optional[str] = Field(default="Viewer")  # Self-registration defaults safely to Viewer


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "organization": user.organization,
        "role": user.role.name if user.role else "Viewer",
        "is_active": user.is_active,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    # Prevent privilege escalation: self-registration allows Viewer or Analyst only
    allowed_role = payload.role if payload.role in ("Viewer", "Analyst") else "Viewer"
    role = db.query(Role).filter(Role.name == allowed_role).first()
    if not role:
        role = Role(name="Viewer", description="Read-only access", permissions={"read": True})
        db.add(role)
        db.flush()

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        organization=payload.organization.strip() if payload.organization else None,
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id), role.name, {"email": user.email})
    record_audit(db, "user.register", user=user, resource_type="user", resource_id=user.id, request=request)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    role_name = user.role.name if user.role else "Viewer"
    token = create_access_token(str(user.id), role_name, {"email": user.email})
    record_audit(db, "user.login", user=user, resource_type="user", resource_id=user.id, request=request)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/logout")
def logout(request: Request, db: Session = Depends(get_db)):
    # Stateless JWT logout; clients clear token and we record the event cleanly
    record_audit(db, "user.logout", resource_type="session", request=request)
    return {"status": "logged_out", "message": "Signed out successfully."}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return _serialize_user(user)
