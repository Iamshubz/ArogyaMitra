from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.api.dependencies import require_roles
from app.core.audit import record_audit_log
from app.db.dependencies import get_db
from app.db.models import AuditLog, HealthcareFacility, PatientAccessGrant, User
from app.schemas.patient_services import FacilityCreate, FacilityResponse

router = APIRouter(prefix="/admin", tags=["administration"])


@router.post("/healthcare-workers/{user_id}/approve")
def approve_worker(
    user_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    worker = db.scalar(
        select(User).options(joinedload(User.worker_profile)).where(User.id == user_id)
    )
    if worker is None or worker.role != "healthcare_worker" or worker.worker_profile is None:
        raise HTTPException(status_code=404, detail="Healthcare worker not found")
    worker.worker_profile.is_approved = True
    worker.worker_profile.approval_status = "approved"
    worker.worker_profile.rejection_reason = None
    record_audit_log(db, current_user.id, "staff.approved", "user", worker.id)
    db.commit()
    return {"status": "approved"}


@router.post("/healthcare-workers/{user_id}/reject")
def reject_worker(
    user_id: int,
    reason: Optional[str] = Query(default=None, max_length=300),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    worker = db.scalar(
        select(User).options(joinedload(User.worker_profile)).where(User.id == user_id)
    )
    if worker is None or worker.role != "healthcare_worker" or worker.worker_profile is None:
        raise HTTPException(status_code=404, detail="Healthcare worker not found")
    worker.worker_profile.is_approved = False
    worker.worker_profile.approval_status = "rejected"
    worker.worker_profile.rejection_reason = reason or "Verification incomplete"
    record_audit_log(db, current_user.id, "staff.rejected", "user", worker.id, worker.worker_profile.rejection_reason)
    db.commit()
    return {"status": "rejected"}


@router.post("/patient-access/{patient_id}/workers/{worker_id}")
def grant_patient_access(
    patient_id: int,
    worker_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    patient = db.get(User, patient_id)
    worker = db.get(User, worker_id)
    if patient is None or patient.role != "patient" or worker is None or worker.role != "healthcare_worker":
        raise HTTPException(status_code=404, detail="Patient or healthcare worker not found")
    existing = db.scalar(
        select(PatientAccessGrant).where(
            PatientAccessGrant.patient_id == patient_id,
            PatientAccessGrant.worker_id == worker_id,
        )
    )
    if existing is None:
        db.add(PatientAccessGrant(patient_id=patient_id, worker_id=worker_id))
        record_audit_log(db, current_user.id, "patient.assigned", "patient_access", patient_id, f"worker={worker_id}")
        db.commit()
    return {"status": "granted"}


@router.get("/assignments")
def list_assignments(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    grants = db.scalars(select(PatientAccessGrant).order_by(PatientAccessGrant.created_at.desc())).all()
    items: list[dict] = []
    for g in grants:
        p = db.get(User, g.patient_id)
        w = db.get(User, g.worker_id)
        items.append({
            "id": g.id,
            "patient_id": g.patient_id,
            "patient_name": p.full_name if p else f"Patient #{g.patient_id}",
            "worker_id": g.worker_id,
            "worker_name": w.full_name if w else f"Worker #{g.worker_id}",
            "created_at": g.created_at,
        })
    return items


@router.get("/users")
def list_users(
    search: Optional[str] = Query(default=None, max_length=120),
    role: Optional[str] = Query(default=None),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    query = select(User).options(joinedload(User.worker_profile)).order_by(User.created_at.desc())
    if role:
        query = query.where(User.role == role)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(or_(User.full_name.ilike(term), User.email.ilike(term)))
    users = db.scalars(query).all()
    return [
        {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
            "worker_approved": user.worker_profile.is_approved if user.worker_profile else None,
            "is_doctor": user.worker_profile.is_doctor if user.worker_profile else None,
            "approval_status": user.worker_profile.approval_status if user.worker_profile else None,
            "specialization": user.worker_profile.specialization if user.worker_profile else None,
            "created_at": user.created_at,
        }
        for user in users
    ]


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    is_active: bool,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id and not is_active:
        raise HTTPException(status_code=422, detail="You cannot deactivate your own admin account")
    user.is_active = is_active
    record_audit_log(db, current_user.id, "user.status_updated", "user", user.id, f"active={is_active}")
    db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": r.id,
            "actor_id": r.actor_id,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/facilities", response_model=list[FacilityResponse])
def admin_list_facilities(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[HealthcareFacility]:
    return list(db.scalars(select(HealthcareFacility).order_by(HealthcareFacility.name)).all())


@router.post("/facilities", response_model=FacilityResponse, status_code=201)
def admin_create_facility(
    payload: FacilityCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> HealthcareFacility:
    facility = HealthcareFacility(**payload.model_dump())
    db.add(facility)
    record_audit_log(db, current_user.id, "facility.created", "facility", None, payload.name[:100])
    db.commit()
    db.refresh(facility)
    return facility


@router.delete("/facilities/{facility_id}", status_code=204)
def admin_delete_facility(
    facility_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> None:
    facility = db.get(HealthcareFacility, facility_id)
    if facility is None:
        raise HTTPException(status_code=404, detail="Facility not found")
    db.delete(facility)
    db.commit()
