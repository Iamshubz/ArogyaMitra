from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.dependencies import get_current_user, require_doctor
from app.core.audit import record_audit_log
from app.db.dependencies import get_db
from app.db.models import Appointment, DoctorAvailabilitySlot, HealthcareWorkerProfile, User

router = APIRouter(prefix="/appointments", tags=["appointments"])


class SlotPublishRequest(BaseModel):
    slot_date: date
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int = Field(default=30, ge=10, le=120)


class AppointmentBookRequest(BaseModel):
    slot_id: int
    reason: Optional[str] = Field(default=None, max_length=1000)


class AppointmentActionRequest(BaseModel):
    doctor_notes: Optional[str] = Field(default=None, max_length=2000)
    follow_up_date: Optional[date] = None
    follow_up_instructions: Optional[str] = Field(default=None, max_length=2000)


def _generate_slots(start_hhmm: str, end_hhmm: str, duration: int) -> list[tuple[str, str]]:
    start_dt = datetime.strptime(start_hhmm, "%H:%M")
    end_dt = datetime.strptime(end_hhmm, "%H:%M")
    if end_dt <= start_dt:
        raise HTTPException(status_code=422, detail="End time must be after start time")
    result: list[tuple[str, str]] = []
    cursor = start_dt
    step = timedelta(minutes=duration)
    while cursor + step <= end_dt:
        result.append((cursor.strftime("%H:%M"), (cursor + step).strftime("%H:%M")))
        cursor += step
    if not result:
        raise HTTPException(status_code=422, detail="Time window is shorter than slot duration")
    return result


@router.get("/doctors")
def list_verified_doctors(
    specialization: Optional[str] = Query(default=None, max_length=120),
    search: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = (
        select(User)
        .join(HealthcareWorkerProfile, HealthcareWorkerProfile.user_id == User.id)
        .options(joinedload(User.worker_profile))
        .where(
            User.role == "healthcare_worker",
            User.is_active.is_(True),
            HealthcareWorkerProfile.is_approved.is_(True),
            HealthcareWorkerProfile.is_doctor.is_(True),
        )
    )
    if specialization:
        query = query.where(HealthcareWorkerProfile.specialization.ilike(f"%{specialization.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            User.full_name.ilike(term)
            | HealthcareWorkerProfile.facility_name.ilike(term)
            | HealthcareWorkerProfile.specialization.ilike(term)
        )
    doctors = db.scalars(query.order_by(User.full_name)).all()
    items: list[dict] = []
    today = date.today()
    for doc in doctors:
        wp = doc.worker_profile
        open_count = len(
            db.scalars(
                select(DoctorAvailabilitySlot.id).where(
                    DoctorAvailabilitySlot.doctor_id == doc.id,
                    DoctorAvailabilitySlot.slot_date >= today,
                    DoctorAvailabilitySlot.is_active.is_(True),
                    DoctorAvailabilitySlot.is_booked.is_(False),
                )
            ).all()
        )
        items.append({
            "id": doc.id,
            "full_name": doc.full_name,
            "email": doc.email,
            "facility_name": wp.facility_name if wp else None,
            "specialization": wp.specialization if wp else None,
            "designation": wp.designation if wp else None,
            "experience_years": wp.experience_years if wp else None,
            "bio": wp.bio if wp else None,
            "open_slots": open_count,
        })
    return items


@router.post("/slots", status_code=201)
def publish_slots(
    payload: SlotPublishRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> list[dict]:
    pairs = _generate_slots(payload.start_time, payload.end_time, payload.duration_minutes)
    created: list[DoctorAvailabilitySlot] = []
    for start_t, end_t in pairs:
        existing = db.scalar(
            select(DoctorAvailabilitySlot).where(
                DoctorAvailabilitySlot.doctor_id == current_user.id,
                DoctorAvailabilitySlot.slot_date == payload.slot_date,
                DoctorAvailabilitySlot.start_time == start_t,
            )
        )
        if existing is not None:
            continue
        slot = DoctorAvailabilitySlot(
            doctor_id=current_user.id,
            slot_date=payload.slot_date,
            start_time=start_t,
            end_time=end_t,
            duration_minutes=payload.duration_minutes,
        )
        db.add(slot)
        created.append(slot)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="One or more consultation slots already exist") from exc
    return [
        {
            "id": s.id,
            "doctor_id": s.doctor_id,
            "slot_date": s.slot_date.isoformat(),
            "start_time": s.start_time,
            "end_time": s.end_time,
            "duration_minutes": s.duration_minutes,
            "is_booked": s.is_booked,
        }
        for s in created
    ]


@router.get("/doctors/{doctor_id}/slots")
def list_doctor_slots(
    doctor_id: int,
    include_booked: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = select(DoctorAvailabilitySlot).where(
        DoctorAvailabilitySlot.doctor_id == doctor_id,
        DoctorAvailabilitySlot.is_active.is_(True),
    )
    if not include_booked:
        query = query.where(DoctorAvailabilitySlot.is_booked.is_(False))
    slots = db.scalars(query.order_by(DoctorAvailabilitySlot.slot_date, DoctorAvailabilitySlot.start_time)).all()
    return [
        {
            "id": s.id,
            "doctor_id": s.doctor_id,
            "slot_date": s.slot_date.isoformat(),
            "start_time": s.start_time,
            "end_time": s.end_time,
            "duration_minutes": s.duration_minutes,
            "is_booked": s.is_booked,
        }
        for s in slots
    ]


@router.delete("/slots/{slot_id}", status_code=204)
def remove_slot(
    slot_id: int,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
) -> None:
    slot = db.get(DoctorAvailabilitySlot, slot_id)
    if slot is None or (current_user.role != "admin" and slot.doctor_id != current_user.id):
        raise HTTPException(status_code=404, detail="Slot not found")
    if slot.is_booked:
        raise HTTPException(status_code=409, detail="Cannot remove a booked consultation slot")
    db.delete(slot)
    db.commit()


@router.post("/book", status_code=201)
def book_appointment(
    payload: AppointmentBookRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if current_user.role not in {"patient", "admin"}:
        raise HTTPException(status_code=403, detail="Only patients can request appointments")

    slot = db.get(DoctorAvailabilitySlot, payload.slot_id)
    if slot is None or not slot.is_active:
        raise HTTPException(status_code=404, detail="Consultation slot not found")
    if slot.is_booked:
        raise HTTPException(status_code=409, detail="This consultation slot has already been booked")

    # Double-check overlapping active appointment for the same doctor & time
    overlap = db.scalar(
        select(Appointment.id).where(
            Appointment.doctor_id == slot.doctor_id,
            Appointment.appointment_date == slot.slot_date,
            Appointment.start_time == slot.start_time,
            Appointment.status.in_(("pending", "confirmed")),
        )
    )
    if overlap is not None:
        slot.is_booked = True
        db.commit()
        raise HTTPException(status_code=409, detail="This consultation slot is already reserved")

    # Atomically reserve slot
    slot.is_booked = True
    appt = Appointment(
        patient_id=current_user.id,
        doctor_id=slot.doctor_id,
        slot_id=slot.id,
        appointment_date=slot.slot_date,
        start_time=slot.start_time,
        end_time=slot.end_time,
        status="pending",
        reason=payload.reason,
    )
    db.add(appt)
    record_audit_log(db, current_user.id, "appointment.requested", "appointment", None, f"doctor={slot.doctor_id}")
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(db, appt)


def _serialize_appointment(db: Session, appt: Appointment) -> dict:
    patient = db.get(User, appt.patient_id)
    doctor = db.get(User, appt.doctor_id)
    return {
        "id": appt.id,
        "patient_id": appt.patient_id,
        "patient_name": patient.full_name if patient else f"Patient #{appt.patient_id}",
        "doctor_id": appt.doctor_id,
        "doctor_name": doctor.full_name if doctor else f"Doctor #{appt.doctor_id}",
        "slot_id": appt.slot_id,
        "appointment_date": appt.appointment_date.isoformat(),
        "start_time": appt.start_time,
        "end_time": appt.end_time,
        "status": appt.status,
        "reason": appt.reason,
        "doctor_notes": appt.doctor_notes,
        "follow_up_date": appt.follow_up_date.isoformat() if appt.follow_up_date else None,
        "follow_up_instructions": appt.follow_up_instructions,
        "created_at": appt.created_at,
    }


@router.get("")
def list_appointments(
    status: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = select(Appointment)
    if current_user.role == "patient":
        query = query.where(Appointment.patient_id == current_user.id)
    elif current_user.role == "healthcare_worker":
        query = query.where(Appointment.doctor_id == current_user.id)
    if status:
        query = query.where(Appointment.status == status)
    rows = db.scalars(query.order_by(Appointment.appointment_date.desc(), Appointment.start_time.asc())).all()
    return [_serialize_appointment(db, row) for row in rows]


@router.patch("/{appointment_id}/{action}")
def transition_appointment(
    appointment_id: int,
    action: str,
    payload: Optional[AppointmentActionRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if action not in {"confirm", "decline", "cancel", "complete"}:
        raise HTTPException(status_code=422, detail="Invalid appointment action")
    appt = db.get(Appointment, appointment_id)
    if appt is None:
        raise HTTPException(status_code=404, detail="Appointment not found")

    is_patient_owner = current_user.role == "patient" and appt.patient_id == current_user.id
    is_doctor_owner = (
        current_user.role == "healthcare_worker"
        and appt.doctor_id == current_user.id
        and current_user.worker_profile
        and current_user.worker_profile.is_approved
    )
    is_admin = current_user.role == "admin"

    if action == "cancel":
        if not (is_patient_owner or is_doctor_owner or is_admin):
            raise HTTPException(status_code=403, detail="Not authorized to cancel this appointment")
        appt.status = "cancelled"
        if appt.slot_id:
            slot = db.get(DoctorAvailabilitySlot, appt.slot_id)
            if slot:
                slot.is_booked = False
    else:
        if not (is_doctor_owner or is_admin):
            raise HTTPException(status_code=403, detail="Only the doctor or administrator can update this appointment")
        if action == "confirm":
            appt.status = "confirmed"
        elif action == "decline":
            appt.status = "declined"
            if appt.slot_id:
                slot = db.get(DoctorAvailabilitySlot, appt.slot_id)
                if slot:
                    slot.is_booked = False
        elif action == "complete":
            appt.status = "completed"
        if payload:
            if payload.doctor_notes is not None:
                appt.doctor_notes = payload.doctor_notes
            if payload.follow_up_date is not None:
                appt.follow_up_date = payload.follow_up_date
            if payload.follow_up_instructions is not None:
                appt.follow_up_instructions = payload.follow_up_instructions

    record_audit_log(db, current_user.id, f"appointment.{action}", "appointment", appt.id)
    db.commit()
    db.refresh(appt)
    return _serialize_appointment(db, appt)
