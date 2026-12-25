# ArogyaMitra — Deployment Guide

## Option 1: Docker Compose (Recommended for clean setup)

1. Copy environment values and set strong secrets (`JWT_SECRET_KEY`, `POSTGRES_PASSWORD`).
2. Start PostgreSQL, FastAPI backend (auto-runs `alembic upgrade head`), and Nginx frontend:
   ```bash
   docker compose up --build -d
   ```
3. Optionally seed synthetic demo accounts & 21+ multilingual guides:
   ```bash
   docker compose exec backend python scripts/seed_demo.py
   ```
4. Open `http://localhost:8080` (frontend) and `http://localhost:8000/docs` (API docs).

## Option 2: Local Development

### Backend
```bash
cd backend
cp .env.example .env  # update DATABASE_URL, JWT_SECRET_KEY, OPENAI_API_KEY/GEMINI_API_KEY
# For offline local demo without Postgres, set DATABASE_URL=sqlite:///./arogyamitra_dev.db
.venv/bin/alembic upgrade head
.venv/bin/python scripts/seed_demo.py
.venv/bin/uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Environment Variables Reference

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL/Supabase URL or SQLite URL for local dev |
| `JWT_SECRET_KEY` | Random 32+ char secret (required outside dev/test) |
| `FRONTEND_ORIGIN` | Comma-separated allowed CORS origins |
| `AI_PROVIDER` | `auto` \| `openai` \| `gemini` \| `local` |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | OpenAI chat, translation, vision |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Optional Google Gemini adapter |
| `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` | Optional private Supabase Storage (falls back to local `private_uploads/`) |
| `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` | Optional Web Push notifications |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_FROM_NUMBER` | Optional caregiver SMS |
