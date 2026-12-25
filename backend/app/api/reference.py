from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.db.models import LanguagePreference
from app.services.ai_healthcare import SUPPORTED_LANGUAGES

router = APIRouter(prefix="/reference", tags=["reference data"])


@router.get("/languages")
def list_languages(db: Session = Depends(get_db)) -> list[dict[str, str]]:
    db_langs = list(db.scalars(select(LanguagePreference).order_by(LanguagePreference.id)).all())
    meta = {item["code"]: item for item in SUPPORTED_LANGUAGES}
    if not db_langs:
        return SUPPORTED_LANGUAGES
    return [
        {
            "code": lang.code,
            "name": lang.name,
            "speech_code": meta.get(lang.code, {}).get("speech_code", "en-IN"),
            "ui_ready": meta.get(lang.code, {}).get("ui_ready", "ai"),
        }
        for lang in db_langs
    ]
