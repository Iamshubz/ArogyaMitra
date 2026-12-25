from __future__ import annotations

from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_token_payload
from app.db.dependencies import get_db
from app.db.models import RevokedToken, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token_payload(credentials.credentials)
        if payload.get("type") not in (None, "access"):
            raise jwt.InvalidTokenError("Invalid token type")
        user_id = int(payload["sub"])
        jti = payload.get("jti")
    except (ValueError, jwt.InvalidTokenError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if isinstance(jti, str):
        revoked = db.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti))
        if revoked is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been logged out",
                headers={"WWW-Authenticate": "Bearer"},
            )

    user = db.scalar(
        select(User)
        .options(
            joinedload(User.preferred_language),
            joinedload(User.patient_profile),
            joinedload(User.worker_profile),
        )
        .where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is unavailable")
    return user


def require_roles(*roles: str):
    def role_dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return role_dependency


def require_doctor(user: User = Depends(get_current_user)) -> User:
    if user.role == "admin":
        return user
    if (
        user.role == "healthcare_worker"
        and user.worker_profile
        and user.worker_profile.is_approved
        and user.worker_profile.is_doctor
    ):
        return user
    raise HTTPException(status_code=403, detail="An approved doctor account is required")


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
