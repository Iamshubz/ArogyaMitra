from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def validate_password_strength(password: str) -> Optional_str:
    if len(password.strip()) < 8:
        return "Password must be at least 8 characters long"
    if password.strip().lower() in {"password", "12345678", "qwertyui", "abcdefgh"}:
        return "Please choose a stronger password"
    return None


Optional_str = Any  # type hint helper for Python 3.9


def create_access_token(subject: str, role: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "jti": uuid4().hex,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": expires_at,
    }
    if role:
        payload["role"] = role
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(subject: str) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    jti = uuid4().hex
    token = jwt.encode(
        {
            "sub": subject,
            "jti": jti,
            "type": "refresh",
            "iat": int(now.timestamp()),
            "exp": expires_at,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return token, jti, expires_at


def decode_token_payload(token: str) -> dict[str, Any]:
    payload = jwt.decode(
        token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
    )
    subject = payload.get("sub")
    if not isinstance(subject, str):
        raise jwt.InvalidTokenError("Token subject is missing")
    return payload


def decode_access_token(token: str) -> str:
    payload = decode_token_payload(token)
    if payload.get("type") not in (None, "access"):
        raise jwt.InvalidTokenError("Invalid token type")
    return str(payload["sub"])


class SlidingWindowRateLimiter:
    """Thread-safe in-memory rate limiter for auth and AI routes."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        if settings.environment.lower() == "test":
            return True
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()
