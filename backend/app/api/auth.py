"""Auth router: JWT login."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import create_access_token, login_rate_limiter, verify_password
from app.config import Settings, get_settings
from app.db.models import AuditLog, User
from app.db.session import get_db
from app.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class UserOut(BaseModel):
    id: int
    email: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    client_host = request.client.host if request.client else "unknown"
    login_rate_limiter.check(f"{client_host}:{body.email.lower()}")

    user = db.query(User).filter(User.email == body.email.strip().lower()).one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        settings=settings,
    )
    db.add(
        AuditLog(
            actor=user.email,
            event="user_login",
            entity="user",
            entity_id=str(user.id),
            details={"role": user.role},
        )
    )
    db.commit()
    return LoginResponse(
        access_token=token,
        user=UserOut(id=user.id, email=user.email, role=user.role),
    )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(id=user.id, email=user.email, role=user.role)
