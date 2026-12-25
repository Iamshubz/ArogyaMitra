from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_client_ip, get_current_user
from app.api.records import _can_access_patient
from app.core.config import settings
from app.core.security import rate_limiter
from app.db.dependencies import get_db
from app.db.models import (
    AIConversation,
    AIMessage,
    AIProcessingLog,
    DocumentTranslation,
    ExtractedMedicalEntity,
    HealthcareContent,
    MedicalDocument,
    User,
)
from app.schemas.ai import (
    ChatRequest,
    ChatResponse,
    ExtractionResponse,
    RecommendationResponse,
    SimplificationResponse,
    SymptomRequest,
    SymptomResponse,
    TextProcessingRequest,
    TranslationResponse,
    VisionResponse,
)
from app.services.ai_healthcare import (
    DISCLAIMER,
    analyze_medical_image,
    chat_with_patient,
    detect_urgent_message,
    extract_entities,
    simplify_text_with_meta,
    symptom_guidance,
    translate_text_with_meta,
)

router = APIRouter(prefix="/ai", tags=["AI healthcare assistance"])


def _document_for_user(document_id: int, current_user: User, db: Session) -> MedicalDocument:
    document = db.get(MedicalDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Medical document not found")
    _can_access_patient(db, current_user, document.patient_id)
    return document


def _log(
    db: Session,
    user_id: int,
    operation: str,
    source: str | None = None,
    target: str | None = None,
    provider: str = "local",
    status: str = "completed",
) -> None:
    db.add(
        AIProcessingLog(
            user_id=user_id,
            operation=operation,
            input_language=source,
            output_language=target,
            provider=provider[:40],
            status=status,
        )
    )


def _retrieve_kb_context(db: Session, message: str, language: str) -> list[dict[str, str]]:
    words = [w.strip("?,.;:!()").lower() for w in message.split() if len(w) > 3]
    if not words:
        return []
    clauses = [HealthcareContent.title.ilike(f"%{w}%") for w in words[:5]]
    clauses.extend(HealthcareContent.body.ilike(f"%{w}%") for w in words[:3])
    rows = db.scalars(
        select(HealthcareContent)
        .where(HealthcareContent.status == "published", or_(*clauses))
        .limit(4)
    ).all()
    if not rows and language != "en":
        rows = db.scalars(
            select(HealthcareContent)
            .where(HealthcareContent.status == "published", HealthcareContent.language_code == language)
            .limit(2)
        ).all()
    return [
        {
            "title": row.title,
            "source": row.source_name or "ArogyaMitra Health Education",
            "excerpt": row.description[:220],
        }
        for row in rows
    ]


@router.post("/translation", response_model=TranslationResponse)
def translate(
    payload: TextProcessingRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TranslationResponse:
    if not rate_limiter.allow(f"ai:translate:{get_client_ip(request)}", settings.rate_limit_ai_per_minute):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please try again shortly.")
    document = _document_for_user(payload.document_id, current_user, db) if payload.document_id is not None else None
    translated, provider, warnings = translate_text_with_meta(
        payload.text, payload.source_language, payload.target_language
    )
    if document is not None:
        db.add(
            DocumentTranslation(
                document_id=document.id,
                created_by_id=current_user.id,
                source_language=payload.source_language,
                target_language=payload.target_language,
                original_text=payload.text,
                translated_text=translated,
            )
        )
    _log(db, current_user.id, "translation", payload.source_language, payload.target_language, provider)
    db.commit()
    return TranslationResponse(
        source_language=payload.source_language,
        target_language=payload.target_language,
        original_text=payload.text,
        translated_text=translated,
        provider=provider,
        verification_warnings=warnings,
        disclaimer=DISCLAIMER,
    )


@router.post("/simplification", response_model=SimplificationResponse)
def simplify(
    payload: TextProcessingRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SimplificationResponse:
    if not rate_limiter.allow(f"ai:simplify:{get_client_ip(request)}", settings.rate_limit_ai_per_minute):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please try again shortly.")
    if payload.document_id is not None:
        _document_for_user(payload.document_id, current_user, db)
    simplified, provider = simplify_text_with_meta(payload.text, payload.target_language)
    _log(db, current_user.id, "simplification", payload.source_language, payload.target_language, provider)
    db.commit()
    return SimplificationResponse(
        original_text=payload.text,
        simplified_text=simplified,
        target_language=payload.target_language,
        provider=provider,
        disclaimer=DISCLAIMER,
    )


@router.post("/extract", response_model=ExtractionResponse)
def extract(
    payload: TextProcessingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ExtractionResponse:
    document = _document_for_user(payload.document_id, current_user, db) if payload.document_id is not None else None
    entities = extract_entities(payload.text)
    if document is not None:
        for entity in entities:
            db.add(
                ExtractedMedicalEntity(
                    document_id=document.id,
                    created_by_id=current_user.id,
                    entity_type=str(entity["entity_type"]),
                    value=str(entity["value"]),
                    confidence=str(entity["confidence"]),
                    review_required=True,
                )
            )
    _log(db, current_user.id, "entity_extraction", payload.source_language)
    db.commit()
    return ExtractionResponse(entities=entities, disclaimer=DISCLAIMER)


@router.post("/symptoms", response_model=SymptomResponse)
def symptoms(
    payload: SymptomRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SymptomResponse:
    guidance = symptom_guidance(payload.symptom, payload.severity)
    _log(db, current_user.id, "symptom_guidance", payload.language)
    db.commit()
    return SymptomResponse(
        symptom=payload.symptom,
        overview=guidance.overview,
        self_care=guidance.self_care,
        warning_signs=guidance.warning_signs,
        seek_care=guidance.seek_care,
        emergency=guidance.emergency,
        disclaimer=DISCLAIMER,
    )


@router.get("/recommendations", response_model=RecommendationResponse)
def recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    language = current_user.preferred_language.code
    query = (
        select(HealthcareContent)
        .where(HealthcareContent.status == "published", HealthcareContent.language_code == language)
        .order_by(HealthcareContent.publication_date.desc())
        .limit(5)
    )
    content = list(db.scalars(query).all())
    if not content and language != "en":
        content = list(
            db.scalars(
                select(HealthcareContent)
                .where(HealthcareContent.status == "published", HealthcareContent.language_code == "en")
                .order_by(HealthcareContent.publication_date.desc())
                .limit(5)
            ).all()
        )
    return RecommendationResponse(
        items=[
            {"id": item.id, "title": item.title, "category": item.category, "language_code": item.language_code}
            for item in content
        ],
        reason="Recommendations are based only on your language preference and published health education content.",
        disclaimer=DISCLAIMER,
    )


@router.get("/conversations")
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(
        select(AIConversation)
        .where(AIConversation.user_id == current_user.id)
        .order_by(AIConversation.updated_at.desc())
    ).all()
    return [
        {
            "id": row.id,
            "title": row.title,
            "language_code": row.language_code,
            "updated_at": row.updated_at,
        }
        for row in rows
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    conv = db.get(AIConversation, conversation_id)
    if conv is None or conv.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = db.scalars(
        select(AIMessage)
        .where(AIMessage.conversation_id == conv.id)
        .order_by(AIMessage.created_at.asc())
    ).all()
    return {
        "id": conv.id,
        "title": conv.title,
        "language_code": conv.language_code,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "urgent_flag": m.urgent_flag,
                "provider": m.provider,
                "sources": json.loads(m.sources_json) if m.sources_json else [],
                "created_at": m.created_at,
            }
            for m in msgs
        ],
    }


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    conv = db.get(AIConversation, conversation_id)
    if conv is None or conv.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conv)
    db.commit()


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    if not rate_limiter.allow(f"ai:chat:{get_client_ip(request)}", settings.rate_limit_ai_per_minute):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please try again shortly.")

    conv: AIConversation | None = None
    history: list[dict[str, str]] = []
    if payload.conversation_id is not None:
        conv = db.get(AIConversation, payload.conversation_id)
        if conv is None or conv.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Conversation not found")
        prev_msgs = db.scalars(
            select(AIMessage)
            .where(AIMessage.conversation_id == conv.id)
            .order_by(AIMessage.created_at.asc())
        ).all()
        history = [{"role": m.role, "content": m.content} for m in prev_msgs[-6:]]
    else:
        conv = AIConversation(
            user_id=current_user.id,
            title=payload.message.strip()[:60] or "Health question",
            language_code=payload.language,
        )
        db.add(conv)
        db.flush()

    rag_sources = _retrieve_kb_context(db, payload.message, payload.language)
    urgent = detect_urgent_message(payload.message)
    try:
        answer, provider, urgent = chat_with_patient(
            payload.message, payload.language, rag_sources, history
        )
    except RuntimeError as exc:
        if urgent:
            answer = (
                "Urgent warning: Your message describes symptoms that may require immediate medical care. "
                "Please call India's emergency number 112 or go to the nearest emergency hospital immediately. "
                "Do not wait for an AI assistant."
            )
            provider = "safety_triage_fallback"
        elif rag_sources:
            refs = "\n".join(f"• {s['title']}: {s['excerpt']}" for s in rag_sources[:3])
            answer = (
                "The external AI assistant is currently unreachable. Here is relevant verified "
                f"health education from the ArogyaMitra knowledge base:\n\n{refs}\n\n"
                "Please consult a qualified healthcare professional for personal medical advice."
            )
            provider = "knowledge_base_fallback"
        else:
            _log(db, current_user.id, "chat", payload.language, payload.language, "unavailable", "failed")
            db.commit()
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    db.add(AIMessage(conversation_id=conv.id, role="user", content=payload.message))
    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=answer,
            sources_json=json.dumps(rag_sources) if rag_sources else None,
            urgent_flag=urgent,
            provider=provider,
        )
    )
    conv.updated_at = datetime.now(timezone.utc)
    _log(db, current_user.id, "chat", payload.language, payload.language, provider)
    db.commit()
    return ChatResponse(
        answer=answer,
        conversation_id=conv.id,
        urgent_flag=urgent,
        provider=provider,
        sources=[{"title": s["title"], "source": s["source"]} for s in rag_sources],
        disclaimer=DISCLAIMER,
    )


@router.post("/vision", response_model=VisionResponse)
async def vision(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VisionResponse:
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG, or WEBP image")
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image exceeds the 10 MB limit")
    try:
        answer = analyze_medical_image(file.content_type, content, current_user.preferred_language.code)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    _log(db, current_user.id, "image_analysis", current_user.preferred_language.code, provider="openai")
    db.commit()
    return VisionResponse(filename=file.filename or "medical-image", answer=answer, disclaimer=DISCLAIMER)
