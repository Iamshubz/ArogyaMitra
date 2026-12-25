# ArogyaMitra — Requirements Traceability Matrix

| Requirement | Module / File | Verified Status |
|---|---|---|
| Patient & Healthcare Worker & Doctor registration/login | `backend/app/api/auth.py`, `frontend/src/App.tsx` | Verified (`pytest`) |
| Prevent public admin registration | `backend/app/schemas/auth.py` | Verified (`test_public_registration_cannot_create_admin`) |
| Server-side RBAC, ownership checks & logout revocation | `backend/app/api/dependencies.py`, `auth.py` | Verified (`test_logout_revokes_access_token`, IDOR tests) |
| Private medical document upload, processing, review & retry | `backend/app/api/records.py`, `services/document_processor.py` | Verified (`test_document_upload_process_review_and_idor_blocked`) |
| Local private storage fallback when Supabase unset | `backend/app/core/storage.py` | Verified (pytest) |
| Medical history & unified timeline | `backend/app/api/records.py`, `PatientPages.tsx` | Verified (build + API) |
| 12-language translation & simplification with guardrails | `backend/app/services/ai_healthcare.py`, `TranslationView` | Verified (`test_ai_healthcare.py`) |
| Multi-turn AI assistant with KB RAG & safety triage | `backend/app/api/ai_healthcare.py`, `AIAssistantView` | Verified (API + build) |
| 10+ Symptom guides & 11+ Health education guides (EN/HI/MR) | `backend/scripts/seed_demo.py`, `SymptomGuideView`, `EducationView` | Verified (seed run twice idempotently) |
| Voice assistance with states & speed control | `frontend/src/pages/PatientPages.tsx` (`VoiceAssistantView`) | Verified (build; browser mic depends on device) |
| Medication reminders, duplicate-proof dose logs & adherence | `backend/app/api/patient_services.py`, `RemindersView` | Verified (`test_dose_log_prevents_duplicates_and_caregiver_sms_honest`) |
| Honest Web Push & Twilio SMS status | `backend/app/services/notifications.py` | Verified (reports `unconfigured` when creds unset) |
| Doctor slots, conflict-free booking & slot release on cancel | `backend/app/api/appointments.py`, `DoctorPortalPage` | Verified (`test_doctor_slots_appointment_booking_conflict_and_cancel_release`) |
| Facility search + optional OpenStreetMap fallback | `backend/app/api/facilities.py`, `FacilitiesView` | Verified (`test_admin_analytics_monitoring_audit_and_facilities`) |
| Emergency 112/108/102 + personal contacts CRUD + first aid | `backend/app/api/patient_services.py`, `EmergencyView` | Verified (API + build) |
| Admin real analytics, charts, monitoring & audit logs | `backend/app/api/worker_admin.py`, `AdminPages.tsx`, `Charts.tsx` | Verified (pytest + build) |
| PWA manifest, icons, shell-only service worker, mobile bottom nav | `frontend/public/*`, `App.tsx`, `styles.css` | Verified (`npm run build`) |
| Dockerfiles & Docker Compose | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` | Created (Docker binary not installed in host sandbox) |
| Alembic migrations (`0001` → `0007`) | `backend/alembic/versions/*` | Verified cleanly on fresh SQLite DB |
