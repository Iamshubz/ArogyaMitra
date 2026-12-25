from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./test_arogyamitra.db"

from app.db.models import LanguagePreference, User
from app.db.session import Base, SessionLocal, engine
from app.main import app

Base.metadata.create_all(bind=engine)
client = TestClient(app)


def _register(role: str = "patient", is_doctor: bool = False) -> dict:
    email = f"plat-{role}-{uuid4().hex}@example.com"
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"Test {role}",
            "email": email,
            "password": "StrongPassword123",
            "preferred_language": "en",
            "role": role,
            "is_doctor": is_doctor,
            "specialization": "General Medicine" if is_doctor else None,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _make_admin(user_id: int) -> None:
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        assert user is not None
        user.role = "admin"
        db.commit()
    finally:
        db.close()


def test_health_and_readiness_endpoints():
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 200
    assert client.get("/api/v1/health").json()["database"] == "connected"


def test_logout_revokes_access_token():
    auth = _register("patient")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_public_registration_cannot_create_admin():
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Evil Admin",
            "email": f"evil-{uuid4().hex}@example.com",
            "password": "StrongPassword123",
            "preferred_language": "en",
            "role": "admin",
        },
    )
    assert resp.status_code == 422


def test_document_upload_process_review_and_idor_blocked():
    pat1 = _register("patient")
    pat2 = _register("patient")
    h1 = {"Authorization": f"Bearer {pat1['access_token']}"}
    h2 = {"Authorization": f"Bearer {pat2['access_token']}"}

    sample_rx = b"Dr. Ananya Deshmukh\nParacetamol 500 mg twice daily after food for 3 days\nFever"
    up = client.post(
        "/api/v1/records/documents",
        headers=h1,
        data={"document_type": "prescription", "title": "Fever Rx", "target_language": "mr"},
        files={"file": ("rx.txt", sample_rx, "text/plain")},
    )
    assert up.status_code == 201, up.text
    doc = up.json()
    assert doc["processing_status"] == "review_required"
    assert "Paracetamol" in (doc["extracted_text"] or "")

    # Another patient cannot access or delete
    assert client.get(f"/api/v1/records/documents/{doc['id']}", headers=h2).status_code == 403
    assert client.get(f"/api/v1/records/documents/{doc['id']}/download", headers=h2).status_code == 403
    assert client.delete(f"/api/v1/records/documents/{doc['id']}", headers=h2).status_code == 403

    # Reject unsupported file type
    bad = client.post(
        "/api/v1/records/documents",
        headers=h1,
        data={"document_type": "prescription", "title": "Bad"},
        files={"file": ("script.exe", b"mz", "application/octet-stream")},
    )
    assert bad.status_code == 415

    # Review & mark completed
    rev = client.patch(
        f"/api/v1/records/documents/{doc['id']}/review",
        headers=h1,
        json={"extracted_text": "Verified: Paracetamol 500 mg twice daily", "mark_completed": True},
    )
    assert rev.status_code == 200
    assert rev.json()["processing_status"] == "completed"

    # Cleanup
    assert client.delete(f"/api/v1/records/documents/{doc['id']}", headers=h1).status_code == 204


def test_doctor_slots_appointment_booking_conflict_and_cancel_release():
    admin = _register("patient")
    _make_admin(admin["user"]["id"])
    ah = {"Authorization": f"Bearer {admin['access_token']}"}

    doc = _register("healthcare_worker", is_doctor=True)
    dh = {"Authorization": f"Bearer {doc['access_token']}"}
    pat1 = _register("patient")
    p1h = {"Authorization": f"Bearer {pat1['access_token']}"}
    pat2 = _register("patient")
    p2h = {"Authorization": f"Bearer {pat2['access_token']}"}

    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    # Unapproved doctor cannot publish slots
    unauth = client.post(
        "/api/v1/appointments/slots",
        headers=dh,
        json={"slot_date": tomorrow, "start_time": "09:00", "end_time": "10:00", "duration_minutes": 30},
    )
    assert unauth.status_code == 403

    # Admin approves doctor
    assert client.post(f"/api/v1/admin/healthcare-workers/{doc['user']['id']}/approve", headers=ah).status_code == 200

    # Doctor publishes 2 slots
    pub = client.post(
        "/api/v1/appointments/slots",
        headers=dh,
        json={"slot_date": tomorrow, "start_time": "09:00", "end_time": "10:00", "duration_minutes": 30},
    )
    assert pub.status_code == 201
    slot_id = pub.json()[0]["id"]

    # Patient 1 books first slot
    b1 = client.post("/api/v1/appointments/book", headers=p1h, json={"slot_id": slot_id, "reason": "Fever"})
    assert b1.status_code == 201
    appt_id = b1.json()["id"]

    # Patient 2 cannot double-book same slot
    b2 = client.post("/api/v1/appointments/book", headers=p2h, json={"slot_id": slot_id, "reason": "Cold"})
    assert b2.status_code == 409

    # Doctor confirms appointment
    conf = client.patch(f"/api/v1/appointments/{appt_id}/confirm", headers=dh)
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"

    # Patient 1 cancels -> slot released!
    canc = client.patch(f"/api/v1/appointments/{appt_id}/cancel", headers=p1h)
    assert canc.status_code == 200
    assert canc.json()["status"] == "cancelled"

    # Patient 2 can now book the released slot
    b3 = client.post("/api/v1/appointments/book", headers=p2h, json={"slot_id": slot_id, "reason": "Rebooked"})
    assert b3.status_code == 201


def test_dose_log_prevents_duplicates_and_caregiver_sms_honest():
    pat = _register("patient")
    headers = {"Authorization": f"Bearer {pat['access_token']}"}
    sched = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    rem = client.post(
        "/api/v1/reminders",
        headers=headers,
        json={
            "medication_name": "Metformin",
            "dosage": "500 mg",
            "instructions": "After dinner",
            "scheduled_at": sched,
            "caregiver_consent": True,
            "caregiver_phone": "+919999999999",
        },
    )
    assert rem.status_code == 201
    rid = rem.json()["id"]
    # Without Twilio configured, delivery_status must honestly be unconfigured
    assert rem.json()["delivery_status"] == "unconfigured"

    # Log same dose twice -> updates cleanly without duplicating
    d1 = client.post(f"/api/v1/reminders/{rid}/doses", headers=headers, json={"scheduled_for": sched, "status": "taken"})
    d2 = client.post(f"/api/v1/reminders/{rid}/doses", headers=headers, json={"scheduled_for": sched, "status": "skipped"})
    assert d1.status_code == 201
    assert d2.status_code == 201
    assert d1.json()["id"] == d2.json()["id"]
    assert d2.json()["status"] == "skipped"


def test_admin_analytics_monitoring_audit_and_facilities():
    admin = _register("patient")
    _make_admin(admin["user"]["id"])
    ah = {"Authorization": f"Bearer {admin['access_token']}"}

    a = client.get("/api/v1/admin/analytics", headers=ah)
    assert a.status_code == 200
    assert "appointments_by_status" in a.json()
    assert "language_distribution" in a.json()

    s = client.get("/api/v1/admin/system", headers=ah)
    assert s.status_code == 200
    assert s.json()["database_status"] == "connected"
    assert "metrics" in s.json()

    logs = client.get("/api/v1/admin/audit-logs", headers=ah)
    assert logs.status_code == 200
    assert len(logs.json()) >= 1

    fac = client.post(
        "/api/v1/admin/facilities",
        headers=ah,
        json={"name": "Test PHC", "facility_type": "phc", "address": "Main Rd", "region": "Wardha", "emergency_available": True},
    )
    assert fac.status_code == 201
    search = client.get("/api/v1/facilities/search", params={"query": "Test PHC"})
    assert search.status_code == 200
    assert len(search.json()["items"]) >= 1
