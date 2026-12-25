from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.storage import StorageNotConfigured, delete_private, download_private, upload_private
from app.db.dependencies import get_db
from app.db.models import (
    DischargeSummary,
    ExtractedMedicalEntity,
    HealthcareContent,
    MedicalDocument,
    MedicalHistoryEntry,
    MedicalReport,
    PatientAccessGrant,
    Prescription,
    User,
)
from app.schemas.records import (
    ContentCreate,
    ContentResponse,
    DischargeSummaryResponse,
    MedicalHistoryCreate,
    MedicalHistoryResponse,
    MedicalReportResponse,
    PrescriptionCreate,
    PrescriptionResponse,
)
from app.services.ai_healthcare import simplify_text_with_meta, translate_text_with_meta
from app.services.document_processor import extract_structured_data, extract_text_from_file

router = APIRouter(prefix="/records", tags=["healthcare records"])
content_router = APIRouter(prefix="/content", tags=["healthcare content"])
ALLOWED_TYPES = {"application/pdf", "image/jpeg", "image/png", "text/plain"}
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".txt"}


def _approved_worker(user: User) -> None:
    if user.role != "healthcare_worker" or not user.worker_profile or not user.worker_profile.is_approved:
        raise HTTPException(status_code=403, detail="An approved healthcare worker account is required")


def _can_access_patient(db: Session, current_user: User, patient_id: int) -> None:
    if current_user.role == "patient" and current_user.id == patient_id:
        return
    if current_user.role == "healthcare_worker":
        _approved_worker(current_user)
        if (
            db.scalar(
                select(PatientAccessGrant.id).where(
                    PatientAccessGrant.worker_id == current_user.id,
                    PatientAccessGrant.patient_id == patient_id,
                )
            )
            is not None
        ):
            return
    if current_user.role == "admin":
        return
    raise HTTPException(status_code=403, detail="You are not authorized to access this patient's records")


def _serialize_document(doc: MedicalDocument) -> dict:
    structured = None
    if doc.structured_data_json:
        try:
            structured = json.loads(doc.structured_data_json)
        except Exception:
            structured = None
    return {
        "id": doc.id,
        "patient_id": doc.patient_id,
        "document_type": doc.document_type,
        "title": doc.title,
        "description": doc.description,
        "original_filename": doc.original_filename,
        "content_type": doc.content_type,
        "file_size": doc.file_size,
        "document_date": doc.document_date,
        "processing_status": doc.processing_status,
        "extracted_text": doc.extracted_text,
        "structured_data": structured,
        "simplified_explanation": doc.simplified_explanation,
        "translated_explanation": doc.translated_explanation,
        "target_language": doc.target_language,
        "processing_error": doc.processing_error,
        "reviewed_at": doc.reviewed_at,
        "created_at": doc.created_at,
    }


async def _store_upload(file: UploadFile, patient_id: int, document_type: str) -> tuple[MedicalDocument, bytes]:
    suffix = Path(file.filename or "").suffix.lower()
    if file.content_type not in ALLOWED_TYPES or suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Only PDF, JPG, JPEG, and PNG files are supported")
    content = await file.read(settings.max_upload_size + 1)
    if len(content) > settings.max_upload_size:
        raise HTTPException(status_code=413, detail="File exceeds the upload size limit")
    if len(content) == 0:
        raise HTTPException(status_code=422, detail="Uploaded file is empty")
    path = f"{patient_id}/{uuid4().hex}{suffix}"
    try:
        upload_private(path, content, file.content_type)
    except (StorageNotConfigured, httpx.HTTPError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Private document storage is unavailable") from exc
    doc = MedicalDocument(
        patient_id=patient_id,
        uploaded_by_id=0,
        document_type=document_type,
        title=file.filename or "Medical document",
        original_filename=file.filename or "document",
        storage_path=path,
        content_type=file.content_type,
        file_size=len(content),
        processing_status="uploaded",
    )
    return doc, content


def _run_document_processing(
    db: Session,
    doc: MedicalDocument,
    content: bytes,
    target_language: str,
    actor_id: int,
) -> None:
    doc.processing_status = "processing"
    doc.processing_error = None
    doc.target_language = target_language
    try:
        raw_text, method, _ = extract_text_from_file(content, doc.content_type, doc.original_filename)
        doc.extracted_text = raw_text or None
        structured = extract_structured_data(raw_text, doc.document_type, method)
        doc.structured_data_json = structured.model_dump_json()
        if raw_text:
            simplified, _ = simplify_text_with_meta(raw_text, "en")
            doc.simplified_explanation = simplified
            if target_language != "en":
                translated, _, _ = translate_text_with_meta(simplified, "en", target_language)
                doc.translated_explanation = translated
            else:
                doc.translated_explanation = simplified
            for med in structured.medications:
                if med.medicine_name:
                    db.add(
                        ExtractedMedicalEntity(
                            document_id=doc.id,
                            created_by_id=actor_id,
                            entity_type="medicine",
                            value=med.medicine_name,
                            context=med.instructions,
                            confidence="medium",
                            review_required=True,
                        )
                    )
        doc.processing_status = "review_required"
    except Exception as exc:
        doc.processing_status = "failed"
        doc.processing_error = str(exc)[:500]


@router.post("/prescriptions", response_model=PrescriptionResponse, status_code=201)
def create_prescription(
    payload: PrescriptionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Prescription:
    if current_user.role == "patient":
        if payload.patient_id != current_user.id:
            raise HTTPException(status_code=403, detail="Patients can save only their own verified prescriptions")
    elif current_user.role == "healthcare_worker":
        _approved_worker(current_user)
        _can_access_patient(db, current_user, payload.patient_id)
    elif current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    prescription = Prescription(**payload.model_dump(), healthcare_worker_id=current_user.id)
    db.add(prescription)
    record_audit_log(db, current_user.id, "prescription.created", "prescription", None, f"patient={payload.patient_id}")
    db.commit()
    db.refresh(prescription)
    return prescription


@router.get("/prescriptions", response_model=list[PrescriptionResponse])
def list_prescriptions(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Prescription]:
    target = patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    return list(
        db.scalars(
            select(Prescription)
            .where(Prescription.patient_id == target)
            .order_by(Prescription.prescription_date.desc())
        ).all()
    )


@router.post("/documents", status_code=201)
async def upload_document(
    patient_id: Optional[int] = Form(default=None),
    document_type: str = Form(...),
    title: str = Form(...),
    description: Optional[str] = Form(default=None),
    document_date: Optional[date] = Form(default=None),
    target_language: Optional[str] = Form(default=None),
    auto_process: bool = Form(default=True),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    target_patient_id = patient_id or current_user.id
    if current_user.role == "patient" and target_patient_id != current_user.id:
        raise HTTPException(status_code=403, detail="Patients can upload only their own documents")
    if current_user.role == "healthcare_worker":
        _can_access_patient(db, current_user, target_patient_id)
    elif current_user.role not in {"patient", "admin"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    document, content = await _store_upload(file, target_patient_id, document_type)
    document.uploaded_by_id = current_user.id
    document.title = title.strip() or document.title
    document.description = description
    document.document_date = document_date
    db.add(document)
    db.flush()

    if auto_process:
        lang = target_language or (current_user.preferred_language.code if current_user.preferred_language else "en")
        _run_document_processing(db, document, content, lang, current_user.id)

    record_audit_log(db, current_user.id, "document.uploaded", "medical_document", document.id, f"type={document_type}")
    db.commit()
    db.refresh(document)
    return _serialize_document(document)


@router.get("/documents")
def list_documents(
    patient_id: Optional[int] = Query(default=None),
    document_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    target = patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    query = select(MedicalDocument).where(MedicalDocument.patient_id == target)
    if document_type:
        query = query.where(MedicalDocument.document_type == document_type)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                MedicalDocument.title.ilike(term),
                MedicalDocument.description.ilike(term),
                MedicalDocument.original_filename.ilike(term),
            )
        )
    if start_date:
        query = query.where(MedicalDocument.document_date >= start_date)
    if end_date:
        query = query.where(MedicalDocument.document_date <= end_date)
    query = query.order_by(MedicalDocument.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    documents = list(db.scalars(query).all())
    return {
        "page": page,
        "page_size": page_size,
        "items": [_serialize_document(item) for item in documents],
    }


@router.get("/documents/{document_id}")
def get_document_detail(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    document = db.get(MedicalDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    _can_access_patient(db, current_user, document.patient_id)
    return _serialize_document(document)


@router.post("/documents/{document_id}/process")
def process_document(
    document_id: int,
    body: Optional[dict] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    document = db.get(MedicalDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    _can_access_patient(db, current_user, document.patient_id)
    try:
        stored = download_private(document.storage_path)
    except (StorageNotConfigured, httpx.HTTPError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail="Private document storage is unavailable") from exc
    lang = (body or {}).get("target_language") or (
        current_user.preferred_language.code if current_user.preferred_language else "en"
    )
    _run_document_processing(db, document, stored.content, str(lang), current_user.id)
    record_audit_log(db, current_user.id, "document.processed", "medical_document", document.id)
    db.commit()
    db.refresh(document)
    return _serialize_document(document)


@router.patch("/documents/{document_id}/review")
def review_document(
    document_id: int,
    body: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    document = db.get(MedicalDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    _can_access_patient(db, current_user, document.patient_id)
    if "extracted_text" in body and isinstance(body["extracted_text"], str):
        document.extracted_text = body["extracted_text"]
    if "structured_data" in body and body["structured_data"] is not None:
        document.structured_data_json = json.dumps(body["structured_data"])
    if "simplified_explanation" in body:
        document.simplified_explanation = body["simplified_explanation"]
    if "translated_explanation" in body:
        document.translated_explanation = body["translated_explanation"]
    if "target_language" in body:
        document.target_language = body["target_language"]
    if body.get("mark_completed"):
        document.processing_status = "completed"
        document.reviewed_by_id = current_user.id
        document.reviewed_at = datetime.now(timezone.utc)
    record_audit_log(db, current_user.id, "document.reviewed", "medical_document", document.id)
    db.commit()
    db.refresh(document)
    return _serialize_document(document)


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    inline: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    document = db.get(MedicalDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    _can_access_patient(db, current_user, document.patient_id)
    try:
        stored = download_private(document.storage_path)
    except (StorageNotConfigured, httpx.HTTPError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail="Private document storage is unavailable") from exc
    disposition = "inline" if inline else "attachment"
    return Response(
        content=stored.content,
        media_type=document.content_type,
        headers={"Content-Disposition": f'{disposition}; filename="{document.original_filename}"'},
    )


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    document = db.get(MedicalDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    _can_access_patient(db, current_user, document.patient_id)
    try:
        delete_private(document.storage_path)
    except Exception:
        pass
    record_audit_log(db, current_user.id, "document.deleted", "medical_document", document.id)
    db.delete(document)
    db.commit()


@router.post("/reports", response_model=MedicalReportResponse, status_code=201)
async def create_report(
    patient_id: int = Form(...),
    title: str = Form(...),
    report_type: str = Form(...),
    report_date: date = Form(...),
    description: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MedicalReport:
    if current_user.role == "healthcare_worker":
        _can_access_patient(db, current_user, patient_id)
    elif current_user.id != patient_id:
        raise HTTPException(status_code=403, detail="You can create reports only for yourself")
    document, _ = await _store_upload(file, patient_id, "medical_report")
    document.uploaded_by_id = current_user.id
    document.title = title
    document.description = description
    document.document_date = report_date
    db.add(document)
    db.flush()
    report = MedicalReport(
        patient_id=patient_id,
        uploaded_by_id=current_user.id,
        document_id=document.id,
        title=title,
        report_type=report_type,
        report_date=report_date,
        description=description,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/reports", response_model=list[MedicalReportResponse])
def list_reports(
    patient_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MedicalReport]:
    target = patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    return list(
        db.scalars(
            select(MedicalReport).where(MedicalReport.patient_id == target).order_by(MedicalReport.report_date.desc())
        ).all()
    )


@router.post("/discharge-summaries", response_model=DischargeSummaryResponse, status_code=201)
async def create_discharge_summary(
    patient_id: int = Form(...),
    discharge_date: date = Form(...),
    facility_name: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DischargeSummary:
    if current_user.role == "healthcare_worker":
        _can_access_patient(db, current_user, patient_id)
    elif current_user.id != patient_id:
        raise HTTPException(status_code=403, detail="You can create summaries only for yourself")
    document, _ = await _store_upload(file, patient_id, "discharge_summary")
    document.uploaded_by_id = current_user.id
    document.title = "Discharge summary"
    document.document_date = discharge_date
    db.add(document)
    db.flush()
    summary = DischargeSummary(
        patient_id=patient_id,
        uploaded_by_id=current_user.id,
        document_id=document.id,
        discharge_date=discharge_date,
        facility_name=facility_name,
    )
    db.add(summary)
    db.commit()
    db.refresh(summary)
    return summary


@router.get("/discharge-summaries", response_model=list[DischargeSummaryResponse])
def list_discharge_summaries(
    patient_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DischargeSummary]:
    target = patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    return list(
        db.scalars(
            select(DischargeSummary)
            .where(DischargeSummary.patient_id == target)
            .order_by(DischargeSummary.discharge_date.desc())
        ).all()
    )


@router.get("/history", response_model=list[MedicalHistoryResponse])
def list_medical_history(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MedicalHistoryEntry]:
    target = patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    return list(
        db.scalars(
            select(MedicalHistoryEntry)
            .where(MedicalHistoryEntry.patient_id == target)
            .order_by(MedicalHistoryEntry.recorded_date.desc())
        ).all()
    )


@router.post("/history", response_model=MedicalHistoryResponse, status_code=201)
def add_medical_history(
    payload: MedicalHistoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MedicalHistoryEntry:
    target = payload.patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    entry = MedicalHistoryEntry(
        patient_id=target,
        created_by_id=current_user.id,
        category=payload.category,
        title=payload.title.strip(),
        details=payload.details,
        recorded_date=payload.recorded_date,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.delete("/history/{entry_id}", status_code=204)
def delete_medical_history(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    entry = db.get(MedicalHistoryEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="History entry not found")
    _can_access_patient(db, current_user, entry.patient_id)
    db.delete(entry)
    db.commit()


@router.get("/timeline")
def patient_timeline(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    target = patient_id or current_user.id
    _can_access_patient(db, current_user, target)
    events: list[dict] = []
    for doc in db.scalars(select(MedicalDocument).where(MedicalDocument.patient_id == target)).all():
        events.append({
            "kind": "document",
            "id": doc.id,
            "date": (doc.document_date or doc.created_at.date()).isoformat(),
            "title": doc.title,
            "subtitle": f"{doc.document_type} · {doc.processing_status}",
        })
    for rx in db.scalars(select(Prescription).where(Prescription.patient_id == target)).all():
        events.append({
            "kind": "prescription",
            "id": rx.id,
            "date": rx.prescription_date.isoformat(),
            "title": f"{rx.medication_name} ({rx.dosage})",
            "subtitle": rx.instructions,
        })
    for hist in db.scalars(select(MedicalHistoryEntry).where(MedicalHistoryEntry.patient_id == target)).all():
        events.append({
            "kind": hist.category,
            "id": hist.id,
            "date": hist.recorded_date.isoformat(),
            "title": hist.title,
            "subtitle": hist.details or hist.category,
        })
    events.sort(key=lambda item: item["date"], reverse=True)
    return events


@content_router.get("", response_model=list[ContentResponse])
def list_content(
    language_code: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = Query(default=None, max_length=120),
    is_symptom_guide: Optional[bool] = Query(default=None),
    include_drafts: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[HealthcareContent]:
    query = select(HealthcareContent)
    if not include_drafts:
        query = query.where(HealthcareContent.status == "published")
    if language_code:
        query = query.where(HealthcareContent.language_code == language_code)
    if category:
        query = query.where(HealthcareContent.category == category)
    if is_symptom_guide is not None:
        query = query.where(HealthcareContent.is_symptom_guide == is_symptom_guide)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                HealthcareContent.title.ilike(term),
                HealthcareContent.description.ilike(term),
                HealthcareContent.body.ilike(term),
            )
        )
    return list(db.scalars(query.order_by(HealthcareContent.publication_date.desc())).all())


@content_router.get("/{content_id}", response_model=ContentResponse)
def get_content(content_id: int, db: Session = Depends(get_db)) -> HealthcareContent:
    content = db.get(HealthcareContent, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Healthcare content not found")
    return content


@content_router.post("", response_model=ContentResponse, status_code=201)
def create_content(
    payload: ContentCreate,
    current_user: User = Depends(require_roles("healthcare_worker", "admin")),
    db: Session = Depends(get_db),
) -> HealthcareContent:
    if current_user.role == "healthcare_worker":
        _approved_worker(current_user)
    content = HealthcareContent(**payload.model_dump(), author_id=current_user.id)
    db.add(content)
    record_audit_log(db, current_user.id, "content.created", "healthcare_content", None, payload.title[:100])
    db.commit()
    db.refresh(content)
    return content


@content_router.put("/{content_id}", response_model=ContentResponse)
def update_content(
    content_id: int,
    payload: ContentCreate,
    current_user: User = Depends(require_roles("healthcare_worker", "admin")),
    db: Session = Depends(get_db),
) -> HealthcareContent:
    content = db.get(HealthcareContent, content_id)
    if content is None:
        raise HTTPException(status_code=404, detail="Healthcare content not found")
    if current_user.role == "healthcare_worker":
        _approved_worker(current_user)
        if content.author_id != current_user.id:
            raise HTTPException(status_code=403, detail="You may edit only content you created")
    for key, value in payload.model_dump().items():
        setattr(content, key, value)
    db.commit()
    db.refresh(content)
    return content
