# ArogyaMitra — Existing Project Audit (Phase 0)

**Date:** 2026-12-25  
**Git Checkpoint:** Tag `pre-completion-checkpoint` at commit `9421b34` (`main` branch, with pre-existing uncommitted updates in `backend/app/api/{admin,auth,records}.py`, `frontend/src/{App.tsx,main.tsx,services/api.ts}`, `frontend/src/responsive.css`, `docs/DEPLOYMENT.md`).

## 1. Environment & Runtime Findings

| Check | Status | Details |
|---|---|---|
| Python | Available | `Python 3.9.6` inside `backend/.venv` (requires `from __future__ import annotations` and `Optional`/`Union` typing for runtime compatibility) |
| Node / npm | Available | `Node v25.5.0`, `npm 11.8.0` |
| Backend tests (`pytest -q`) | Passing | `12 passed in 1.34s` (using SQLite in-memory/file test DB) |
| Frontend build (`tsc -b && vite build`) | Passing | Built `dist/` in 513ms with zero TypeScript errors |
| Configured `DATABASE_URL` | Externally blocked (sandbox) | Points to `aws-0-ap-northeast-1.pooler.supabase.com` (Supabase Postgres); unreachable from offline sandbox |
| Supabase Storage | Not configured | `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` are unset; uploads returned HTTP 503 (`StorageNotConfigured`) |
| OpenAI API Key | Configured | `OPENAI_API_KEY` is present in `backend/.env` with model `gpt-4o-mini` (external API unreachable inside offline sandbox) |
| Docker / Tesseract | Not installed | Neither `docker` nor `tesseract` binary is present on this host |

## 2. Previously Reported Issues Verification

| Issue | Status | Root Cause & Planned Fix |
|---|---|---|
| Registration returning HTTP 500 | Partially fixed / needs hardening | `register()` checks duplicate email & language, creates `User` + profile, and returns JWT. Needs guaranteed language seeding (`en`, `hi`, `mr`, etc.), blank-name guard, and proper `IntegrityError` handling for DB constraint races. |
| Login returning HTTP 500 | Working in tests / needs hardening | Uses Argon2 (`pwdlib`) + `PyJWT`. Add `joinedload` guards, rate limiting, refresh/session logout support, and clear 401/403 messages. |
| Health endpoint returning HTTP 503 | Expected when DB unreachable | Returns 503 when `SELECT 1` fails against unreachable Supabase Postgres. Will add `/api/v1/health/ready` and rich `/api/v1/health` diagnostics + local SQLite fallback guide for offline demos. |
| Missing database roles | Missing doctor portal | Role column only allows `patient`, `healthcare_worker`, `admin`. Will add `doctor` support via `is_doctor` flag/permission on `HealthcareWorkerProfile` + doctor-specific API endpoints & portal UI, preserving existing `role` values. |
| Alembic migration inconsistencies | Verified linear chain | `0001_initial` → `0002_healthcare_records` → `0003_align_timestamp_nullability` → `0004_ai_healthcare_modules` → `0005_patient_services` → `0006_worker_admin_services`. Will add `0007_complete_platform.py` for new entities and test full upgrade/downgrade on a clean SQLite DB. |
| Frontend/backend API connectivity | Working locally | Vite proxies `/api` to `http://127.0.0.1:8000` and Axios reads `VITE_API_BASE_URL`. |
| CORS configuration | Working (single origin) | `CORSMiddleware` allows `settings.frontend_origin`. Will extend to support comma-separated `FRONTEND_ORIGIN` values safely. |

## 3. Module Audit Table

| Module | Existing Implementation | Missing Functionality | Priority | Verification Status |
|---|---|---|---|---|
| Authentication & RBAC | JWT login/register/me/logout, Argon2 hashing, `patient` / `healthcare_worker` / `admin` roles, worker approval flag | Doctor portal permissions, rate limiting, password strength validation, staff approval/rejection reasons, patient assignment UI, audit logs, session revocation | P0 | Partially implemented |
| Database & Migrations | 6 Alembic migrations (`0001`–`0006`), SQLAlchemy 2.0 models, Postgres/Supabase config | SQLite `check_same_thread` safety, doctor availability, appointments, dose logs, symptom/article translations, AI conversations/messages, caregiver consents, audit logs, system metrics, expanded languages (12+) | P0 | Partially implemented |
| Storage & Document Upload | Private Supabase Storage adapter (`core/storage.py`), PDF/JPG/PNG validation | Private local filesystem storage adapter fallback when Supabase is unset; document preview endpoint; processing status (`uploaded`, `processing`, `review_required`, `completed`, `failed`); retry; search/filter; delete | P1 | Broken without Supabase creds |
| Medical Records & Prescriptions | Prescriptions, reports, discharge summaries, documents list/upload/download | Patient allergies/conditions, medical history timeline, edit/delete, prescription items, document categorization filters, structured review workflow | P1 | Partially implemented |
| AI Document Processing & OCR | Basic regex entity extraction & OpenAI vision endpoint | `pypdf` embedded text extraction, `PyMuPDF`/Pillow rendering & optional Tesseract OCR, structured Pydantic extraction fields, review & edit extracted values, save verified record, create reminders from confirmed items | P1 | Partially implemented |
| Translation & Simplification | Local dictionary for `en→hi` and `en→mr`, 4 glossary terms | Support 12 Indian languages, OpenAI-backed translation/simplification with preservation guardrails (dosage, numbers, negation), side-by-side view, copy, TTS listen, honest fallback label, expanded medical glossary | P1 | Partially implemented |
| ArogyaMitra AI Assistant | Single-turn `/api/v1/ai/chat` calling OpenAI | Multi-turn conversations (`ai_conversations`, `ai_messages`), conversation history, delete, suggested questions, RAG over approved health content, urgent symptom triage, prompt-injection guard, explicit consent banner | P1 | Partially implemented |
| Symptom Information Module | Dynamic `/api/v1/ai/symptoms` generic response | Dedicated Symptom Guide with 10+ structured symptom guides (fever, cough, headache, stomach pain, vomiting, diarrhea, fatigue, dizziness, sore throat, breathing difficulty) in EN/HI/MR with WHO/MoHFW attribution | P1 | Partially implemented |
| Voice Assistance | Basic Web Speech API buttons inside `PatientServices` | Dedicated Voice Assistant screen, meaningful states (ready, listening, processing, speaking, unavailable, unsupported), editable transcript, submit to AI, play/pause/stop, speed control, language capability matrix | P1 | Partially implemented |
| Medication Reminders & Adherence | Basic reminder CRUD + status (`scheduled`, `taken`, `missed`, `cancelled`) | Repeat days, start/end dates, dose logs (prevent duplicates), skipped status, adherence stats, calendar/today view, caregiver consent flag, delivery status distinction, APScheduler/persistent job status, browser Notification API | P1 | Partially implemented |
| Doctor Appointments & Follow-up | Worker follow-ups only | Doctor profiles, consultation slot publishing, patient browse/filter verified doctors, transactional booking with overlap prevention, confirm/decline/cancel/complete, slot release, follow-up notes | P2 | Missing |
| Healthcare Facility Finder | Static `/api/v1/emergency/facilities` DB query | Interactive search page with category filters, city/village/PIN search, distance filter, geolocation with permission, OpenStreetMap/Overpass integration with honest fallback to curated DB directory, directions link | P2 | Partially implemented |
| Emergency Assistance | `/api/v1/emergency/contacts` DB query + `tel:112` button | Dedicated Emergency page, personal saved emergency contacts CRUD, verified national/ambulance numbers (112/108/102), first-aid education guides, nearby emergency facilities | P1 | Partially implemented |
| Multilingual Health Education | Basic `/api/v1/content` + bookmarks | 20+ starter guides across 12+ categories in EN/HI/MR, search & category/language filters, audio reading, sharing, draft/published states, source & translation review status, admin CRUD | P1 | Partially implemented |
| Admin Dashboard & Monitoring | Basic counts (`/admin/analytics`) and status (`/admin/system`) | Real time-series/breakdown analytics (registrations, appointments, documents, languages, adherence, AI requests), Recharts visualizations, API request/latency/error middleware metrics, audit logs, staff approval/rejection, patient assignment UI, facility management | P2 | Partially implemented |
| UI/UX & Accessibility | Single monolithic `App.tsx`, basic CSS, all sidebar items routed to one `WorkspaceNotice` screen | Hospital-grade calm teal (`#0F766E`) design system, dedicated modular pages for every sidebar item, desktop sidebar + mobile bottom nav (Home, Records, AI Assistant, Reminders, Profile), WCAG AA contrast, loading/empty/error states, confirmation dialogs, toast feedback | P2 | Partially implemented |
| Mobile / PWA | Responsive CSS media query | `manifest.webmanifest`, ArogyaMitra SVG/PNG icons, standalone display, service worker (public shell only, never caches private API/medical docs), install prompt, offline indicator | P2 | Missing |
| Testing & QA | 12 backend pytest tests | Comprehensive backend tests (auth, RBAC, uploads, processing, translation preservation, appointments concurrency, reminders/doses, caregiver consent, monitoring, admin), frontend lint/typecheck/build verification | P3 | Partially implemented |
| Docker & Deployment | None | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `.env.example` updates, seed script `backend/scripts/seed_demo.py`, deployment & architecture docs | P3 | Missing |
| Documentation | `SETUP.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md` | All 14 required docs in `docs/` with Mermaid diagrams, traceability matrix, test report, demo walkthrough, completion report | P3 | Partially implemented |
