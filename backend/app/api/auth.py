from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.dependencies import get_client_ip, get_current_user
from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token_payload,
    hash_password,
    rate_limiter,
    validate_password_strength,
    verify_password,
)
from app.db.dependencies import get_db
from app.db.models import (
    HealthcareWorkerProfile,
    LanguagePreference,
    PatientProfile,
    RevokedToken,
    User,
)
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["authentication"])
_bearer = HTTPBearer(auto_error=False)


def get_user_response(user: User) -> UserResponse:
    patient = user.patient_profile
    worker = user.worker_profile
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        role=user.role,
        is_active=user.is_active,
        preferred_language=user.preferred_language,
        age=patient.age if patient else None,
        date_of_birth=patient.date_of_birth if patient else None,
        gender=patient.gender if patient else None,
        address=(patient.address if patient else None) or (worker.address if worker else None),
        blood_group=patient.blood_group if patient else None,
        allergies=patient.allergies if patient else None,
        chronic_conditions=patient.chronic_conditions if patient else None,
        emergency_contact_name=patient.emergency_contact_name if patient else None,
        emergency_contact_phone=patient.emergency_contact_phone if patient else None,
        facility_name=worker.facility_name if worker else None,
        specialization=worker.specialization if worker else None,
        designation=worker.designation if worker else None,
        worker_approved=worker.is_approved if worker else None,
        is_doctor=worker.is_doctor if worker else None,
        approval_status=worker.approval_status if worker else None,
        license_number=worker.license_number if worker else None,
        experience_years=worker.experience_years if worker else None,
        bio=worker.bio if worker else None,
    )


def load_user(db: Session, user_id: int) -> Optional[User]:
    return db.scalar(
        select(User)
        .options(
            joinedload(User.preferred_language),
            joinedload(User.patient_profile),
            joinedload(User.worker_profile),
        )
        .where(User.id == user_id)
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not rate_limiter.allow(f"auth:register:{get_client_ip(request)}", settings.rate_limit_auth_per_minute):
        raise HTTPException(status_code=429, detail="Too many registration attempts. Please wait a minute.")

    pw_error = validate_password_strength(payload.password)
    if pw_error:
        raise HTTPException(status_code=422, detail=pw_error)

    email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    language = db.scalar(
        select(LanguagePreference).where(LanguagePreference.code == payload.preferred_language)
    )
    if language is None:
        # Auto-fallback to English if a valid regional language isn't seeded yet
        language = db.scalar(select(LanguagePreference).where(LanguagePreference.code == "en"))
        if language is None:
            raise HTTPException(status_code=422, detail="Unsupported preferred language")

    full_name = payload.full_name.strip()
    if not full_name:
        raise HTTPException(status_code=422, detail="Full name cannot be blank")

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(payload.password),
        phone_number=payload.phone_number.strip() if payload.phone_number else None,
        role=payload.role,
        preferred_language_id=language.id,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from exc

    if payload.role == "patient":
        db.add(PatientProfile(
            user_id=user.id,
            age=payload.age,
            date_of_birth=payload.date_of_birth,
            gender=payload.gender,
            address=payload.address,
        ))
    else:
        db.add(HealthcareWorkerProfile(
            user_id=user.id,
            designation=payload.designation,
            facility_name=payload.facility_name,
            specialization=payload.specialization,
            address=payload.address,
            is_approved=False,
            is_doctor=payload.is_doctor,
            approval_status="pending",
            license_number=payload.license_number,
        ))

    record_audit_log(db, user.id, "user.registered", "user", user.id, f"role={payload.role},doctor={payload.is_doctor}")
    db.commit()

    user = load_user(db, user.id)
    if user is None:
        raise HTTPException(status_code=500, detail="Unable to load the created account")

    access = create_access_token(str(user.id), user.role)
    refresh, _, _ = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access, refresh_token=refresh, user=get_user_response(user))


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not rate_limiter.allow(f"auth:login:{get_client_ip(request)}", settings.rate_limit_auth_per_minute):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Please wait a minute.")

    user = db.scalar(
        select(User)
        .options(
            joinedload(User.preferred_language),
            joinedload(User.patient_profile),
            joinedload(User.worker_profile),
        )
        .where(User.email == payload.email.lower().strip())
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")

    record_audit_log(db, user.id, "user.login", "user", user.id)
    db.commit()

    access = create_access_token(str(user.id), user.role)
    refresh, _, _ = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access, refresh_token=refresh, user=get_user_response(user))


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(
    body: dict[str, str],
    db: Session = Depends(get_db),
) -> TokenResponse:
    token = body.get("refresh_token", "")
    if not token:
        raise HTTPException(status_code=401, detail="Refresh token is required")
    try:
        payload = decode_token_payload(token)
        if payload.get("type") != "refresh":
            raise jwt.InvalidTokenError("Not a refresh token")
        user_id = int(payload["sub"])
        jti = str(payload.get("jti", ""))
    except (ValueError, jwt.InvalidTokenError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token") from exc

    if jti and db.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti)) is not None:
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    user = load_user(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is unavailable")

    access = create_access_token(str(user.id), user.role)
    new_refresh, _, _ = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access, refresh_token=new_refresh, user=get_user_response(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return get_user_response(current_user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    db: Session = Depends(get_db),
) -> None:
    if credentials is not None:
        try:
            payload = decode_token_payload(credentials.credentials)
            jti = payload.get("jti")
            exp = payload.get("exp")
            if isinstance(jti, str) and exp is not None:
                exists = db.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti))
                if exists is None:
                    db.add(
                        RevokedToken(
                            jti=jti,
                            expires_at=datetime.fromtimestamp(float(exp), tz=timezone.utc),
                        )
                    )
                    db.commit()
        except Exception:
            db.rollback()
    return None
