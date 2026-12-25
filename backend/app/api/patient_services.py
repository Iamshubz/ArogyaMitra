from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.db.dependencies import get_db
from app.db.models import (
    Bookmark,
    DoseLog,
    EmergencyContact,
    HealthcareContent,
    HealthcareFacility,
    MedicationReminder,
    NotificationLog,
    PersonalEmergencyContact,
    User,
)
from app.schemas.patient_services import (
    BookmarkResponse,
    DoseLogCreate,
    DoseLogResponse,
    FacilityResponse,
    PersonalEmergencyContactCreate,
    PersonalEmergencyContactResponse,
    ReminderCreate,
    ReminderResponse,
    VoiceCapabilitiesResponse,
    VoiceSynthesisRequest,
    VoiceSynthesisResponse,
)
from app.services.ai_healthcare import SUPPORTED_LANGUAGES
from app.services.notifications import dispatch_reminder_notification, notification_status_summary

router = APIRouter(tags=["patient services"])
reminder_router = APIRouter(prefix="/reminders", tags=["medication reminders"])
education_router = APIRouter(prefix="/education", tags=["health education"])
emergency_router = APIRouter(prefix="/emergency", tags=["emergency assistance"])
voice_router = APIRouter(prefix="/voice", tags=["voice assistance"])


def _reminder_response(reminder: MedicationReminder) -> ReminderResponse:
    return ReminderResponse(
        id=reminder.id,
        patient_id=reminder.patient_id,
        created_by_id=reminder.created_by_id,
        medication_name=reminder.medication_name,
        dosage=reminder.dosage,
        instructions=reminder.instructions,
        scheduled_at=reminder.scheduled_at,
        end_at=reminder.end_at,
        status=reminder.status,  # type: ignore[arg-type]
        delivery_status=reminder.delivery_status,
        taken_at=reminder.taken_at,
        repeat_days=reminder.repeat_days,
        timezone=reminder.timezone,
        caregiver_consent=reminder.caregiver_consent,
        caregiver_phone=reminder.caregiver_phone,
        prescription_id=reminder.prescription_id,
        notification_attempts=reminder.notification_attempts,
        last_notification_at=reminder.last_notification_at,
    )


def _can_manage_reminder(reminder: MedicationReminder, current_user: User) -> None:
    if current_user.role != "admin" and reminder.patient_id != current_user.id:
        raise HTTPException(status_code=403, detail="You are not authorized to manage this reminder")


@reminder_router.post("", response_model=ReminderResponse, status_code=201)
def create_reminder(
    payload: ReminderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    patient_id = payload.patient_id or current_user.id
    if current_user.role != "admin" and patient_id != current_user.id:
        raise HTTPException(status_code=403, detail="Patients can create reminders only for themselves")
    if payload.end_at and payload.end_at < payload.scheduled_at:
        raise HTTPException(status_code=422, detail="Reminder end time must be after its scheduled time")
    reminder = MedicationReminder(
        patient_id=patient_id,
        created_by_id=current_user.id,
        medication_name=payload.medication_name,
        dosage=payload.dosage,
        instructions=payload.instructions,
        scheduled_at=payload.scheduled_at,
        end_at=payload.end_at,
        repeat_days=payload.repeat_days,
        timezone=payload.timezone,
        caregiver_consent=payload.caregiver_consent,
        caregiver_phone=payload.caregiver_phone,
        prescription_id=payload.prescription_id,
        delivery_status="not_sent",
    )
    db.add(reminder)
    db.flush()
    dispatch_reminder_notification(db, reminder, "in_app")
    if payload.caregiver_consent and payload.caregiver_phone:
        dispatch_reminder_notification(db, reminder, "sms")
    db.commit()
    db.refresh(reminder)
    return _reminder_response(reminder)


@reminder_router.get("", response_model=list[ReminderResponse])
def list_reminders(
    include_completed: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReminderResponse]:
    query = select(MedicationReminder).where(MedicationReminder.patient_id == current_user.id)
    if not include_completed:
        query = query.where(MedicationReminder.status.in_(("scheduled", "missed")))
    reminders = db.scalars(query.order_by(MedicationReminder.scheduled_at)).all()
    return [_reminder_response(item) for item in reminders]


@reminder_router.get("/adherence")
def reminder_adherence(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    logs = list(db.scalars(select(DoseLog).where(DoseLog.patient_id == current_user.id)).all())
    taken = sum(1 for item in logs if item.status == "taken")
    skipped = sum(1 for item in logs if item.status == "skipped")
    missed = sum(1 for item in logs if item.status == "missed")
    total = len(logs)
    rate = round((taken / total) * 100, 1) if total else 0.0
    return {
        "total_logged": total,
        "taken": taken,
        "skipped": skipped,
        "missed": missed,
        "adherence_percent": rate,
        "notification_services": notification_status_summary(),
    }


@reminder_router.get("/notifications")
def list_notification_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(
        select(NotificationLog)
        .where(NotificationLog.user_id == current_user.id)
        .order_by(NotificationLog.created_at.desc())
        .limit(30)
    ).all()
    return [
        {
            "id": r.id,
            "reminder_id": r.reminder_id,
            "channel": r.channel,
            "status": r.status,
            "detail": r.detail,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@reminder_router.post("/{reminder_id}/doses", response_model=DoseLogResponse, status_code=201)
def record_dose_log(
    reminder_id: int,
    payload: DoseLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DoseLog:
    reminder = db.get(MedicationReminder, reminder_id)
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    _can_manage_reminder(reminder, current_user)
    existing = db.scalar(
        select(DoseLog).where(
            DoseLog.reminder_id == reminder.id,
            DoseLog.scheduled_for == payload.scheduled_for,
        )
    )
    if existing is not None:
        # Idempotent update instead of duplicating dose records
        existing.status = payload.status
        existing.notes = payload.notes
        existing.recorded_at = datetime.now(timezone.utc)
        reminder.status = payload.status
        reminder.taken_at = existing.recorded_at if payload.status == "taken" else None
        db.commit()
        db.refresh(existing)
        return existing

    dose = DoseLog(
        reminder_id=reminder.id,
        patient_id=reminder.patient_id,
        scheduled_for=payload.scheduled_for,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(dose)
    reminder.status = payload.status
    reminder.taken_at = datetime.now(timezone.utc) if payload.status == "taken" else None
    db.commit()
    db.refresh(dose)
    return dose


@reminder_router.patch("/{reminder_id}/{status}", response_model=ReminderResponse)
def update_reminder_status(
    reminder_id: int,
    status: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    if status not in {"taken", "skipped", "missed", "cancelled"}:
        raise HTTPException(status_code=422, detail="Status must be taken, skipped, missed, or cancelled")
    reminder = db.get(MedicationReminder, reminder_id)
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    _can_manage_reminder(reminder, current_user)
    now = datetime.now(timezone.utc)
    reminder.status = status
    reminder.taken_at = now if status == "taken" else None
    if status in {"taken", "skipped", "missed"}:
        existing = db.scalar(
            select(DoseLog).where(
                DoseLog.reminder_id == reminder.id,
                DoseLog.scheduled_for == reminder.scheduled_at,
            )
        )
        if existing is None:
            db.add(
                DoseLog(
                    reminder_id=reminder.id,
                    patient_id=reminder.patient_id,
                    scheduled_for=reminder.scheduled_at,
                    status=status,
                )
            )
        else:
            existing.status = status
            existing.recorded_at = now
    db.commit()
    db.refresh(reminder)
    return _reminder_response(reminder)


@reminder_router.delete("/{reminder_id}", status_code=204)
def delete_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    reminder = db.get(MedicationReminder, reminder_id)
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    _can_manage_reminder(reminder, current_user)
    db.delete(reminder)
    db.commit()


@education_router.get("/bookmarks", response_model=list[BookmarkResponse])
def list_bookmarks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Bookmark]:
    return list(
        db.scalars(
            select(Bookmark).where(Bookmark.user_id == current_user.id).order_by(Bookmark.created_at.desc())
        ).all()
    )


@education_router.post("/bookmarks/{content_id}", response_model=BookmarkResponse, status_code=201)
def add_bookmark(
    content_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Bookmark:
    if db.get(HealthcareContent, content_id) is None:
        raise HTTPException(status_code=404, detail="Healthcare content not found")
    bookmark = db.scalar(
        select(Bookmark).where(Bookmark.user_id == current_user.id, Bookmark.content_id == content_id)
    )
    if bookmark is None:
        bookmark = Bookmark(user_id=current_user.id, content_id=content_id)
        db.add(bookmark)
        db.commit()
        db.refresh(bookmark)
    return bookmark


@education_router.delete("/bookmarks/{content_id}", status_code=204)
def remove_bookmark(
    content_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    bookmark = db.scalar(
        select(Bookmark).where(Bookmark.user_id == current_user.id, Bookmark.content_id == content_id)
    )
    if bookmark is not None:
        db.delete(bookmark)
        db.commit()


@emergency_router.get("/contacts")
def emergency_contacts(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    contacts = db.scalars(select(EmergencyContact).where(EmergencyContact.is_verified)).all()
    return [
        {
            "id": item.id,
            "name": item.name,
            "phone_number": item.phone_number,
            "region": item.region,
            "is_verified": item.is_verified,
        }
        for item in contacts
    ]


@emergency_router.get("/personal-contacts", response_model=list[PersonalEmergencyContactResponse])
def list_personal_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PersonalEmergencyContact]:
    return list(
        db.scalars(
            select(PersonalEmergencyContact)
            .where(PersonalEmergencyContact.user_id == current_user.id)
            .order_by(PersonalEmergencyContact.is_primary.desc(), PersonalEmergencyContact.name)
        ).all()
    )


@emergency_router.post("/personal-contacts", response_model=PersonalEmergencyContactResponse, status_code=201)
def add_personal_contact(
    payload: PersonalEmergencyContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PersonalEmergencyContact:
    contact = PersonalEmergencyContact(user_id=current_user.id, **payload.model_dump())
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@emergency_router.delete("/personal-contacts/{contact_id}", status_code=204)
def delete_personal_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    contact = db.get(PersonalEmergencyContact, contact_id)
    if contact is None or contact.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    db.delete(contact)
    db.commit()


@emergency_router.get("/facilities", response_model=list[FacilityResponse])
def emergency_facilities(
    region: Optional[str] = Query(default=None),
    facility_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> list[HealthcareFacility]:
    query = select(HealthcareFacility).where(HealthcareFacility.is_verified)
    if region:
        query = query.where(HealthcareFacility.region.ilike(f"%{region.strip()}%"))
    if facility_type:
        query = query.where(HealthcareFacility.facility_type.ilike(f"%{facility_type.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            HealthcareFacility.name.ilike(term)
            | HealthcareFacility.address.ilike(term)
            | HealthcareFacility.region.ilike(term)
        )
    return list(db.scalars(query.order_by(HealthcareFacility.name)).all())


@voice_router.get("/capabilities", response_model=VoiceCapabilitiesResponse)
def voice_capabilities() -> VoiceCapabilitiesResponse:
    return VoiceCapabilitiesResponse(
        speech_recognition=True,
        speech_synthesis=True,
        supported_languages=[item["speech_code"] for item in SUPPORTED_LANGUAGES],
        fallback="Browser speech support varies by device and language. If unavailable, use the editable text input.",
    )


@voice_router.post("/synthesize", response_model=VoiceSynthesisResponse)
def synthesize_voice(
    payload: VoiceSynthesisRequest,
    current_user: User = Depends(require_roles("patient", "healthcare_worker", "admin")),
) -> VoiceSynthesisResponse:
    return VoiceSynthesisResponse(
        text=payload.text,
        language=payload.language,
        provider="browser",
        audio_available=False,
        message="Use the browser SpeechSynthesis API to play this text. No audio was uploaded or generated by the server.",
    )
