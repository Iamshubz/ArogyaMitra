# ArogyaMitra — Test Report

**Execution Date:** 2026-12-25  
**Environment:** macOS, Python 3.9.6 (`backend/.venv`), Node v25.5.0, SQLite test DB (offline sandbox).

## Automated Backend Tests (`pytest -v`)

- **Result:** **19 passed, 0 failed, 0 skipped** in **2.76s**.
- Test suites:
  - `tests/test_ai_healthcare.py` — 4 passed
  - `tests/test_auth.py` — 2 passed
  - `tests/test_complete_platform.py` — 7 passed (new comprehensive suite)
  - `tests/test_patient_services.py` — 3 passed
  - `tests/test_worker_admin.py` — 3 passed

## Database Migration & Seed Verification

- `alembic upgrade head` against fresh SQLite DB: **PASSED** (`0001_initial` → `0007_complete_platform`).
- `scripts/seed_demo.py` executed twice consecutively: **PASSED** (idempotent).

## Frontend Type Check & Production Build

- `tsc -b && vite build`: **PASSED** in **833ms**
  - `dist/index.html` — 0.84 kB
  - `dist/assets/index-C4iD4SXC.css` — 13.28 kB
  - `dist/assets/index-CLY83xfL.js` — 305.08 kB

## Externally Blocked / Not Executed in Sandbox

- Live PostgreSQL connection to Supabase (`aws-0-ap-northeast-1.pooler.supabase.com`): blocked by offline sandbox network policy.
- Live OpenAI / Gemini API calls & OpenStreetMap live requests: blocked by offline sandbox network policy.
- Docker build / `docker compose up`: `docker` binary not installed on host.
- Tesseract OCR on scanned handwritten prescriptions: `tesseract` binary not installed on host (installed inside `backend/Dockerfile`).
- Real Twilio SMS & Web Push handset delivery: credentials not configured (honestly reported as `unconfigured`).
- Playwright / browser screenshot capture: no Playwright/browser binary run in this CLI session.
