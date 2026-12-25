from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.storage import active_storage_provider
from app.db.session import check_database_connection
from app.services.scheduler import reminder_scheduler

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, object]:
    try:
        check_database_connection()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {
        "status": "ok",
        "database": "connected",
        "ai_provider": settings.active_ai_provider,
        "storage_provider": active_storage_provider(),
        "scheduler": reminder_scheduler.status(),
    }


@router.get("/health/ready")
def readiness_check() -> dict[str, object]:
    try:
        check_database_connection()
        return {"ready": True, "database": "connected"}
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database not ready") from exc
