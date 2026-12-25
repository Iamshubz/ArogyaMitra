from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.ai_healthcare import router as ai_healthcare_router
from app.api.appointments import router as appointments_router
from app.api.auth import router as auth_router
from app.api.facilities import router as facilities_router
from app.api.health import router as health_router
from app.api.patient_services import (
    education_router,
    emergency_router,
    reminder_router,
    voice_router,
)
from app.api.records import content_router, router as records_router
from app.api.reference import router as reference_router
from app.api.users import router as users_router
from app.api.worker_admin import admin_router as worker_admin_router, worker_router
from app.core.config import settings
from app.core.metrics import metrics_collector
from app.services.scheduler import reminder_scheduler


@asynccontextmanager
async def lifespan(_app: FastAPI):
    reminder_scheduler.start()
    yield
    reminder_scheduler.stop()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="ArogyaMitra — AI-Driven Healthcare Assistance Platform for Rural Communities with Multilingual Medical Communication Support.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def collect_metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000.0
    if not request.url.path.startswith("/api/v1/health"):
        metrics_collector.record(request.url.path, response.status_code, duration_ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(records_router, prefix="/api/v1")
app.include_router(content_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(reference_router, prefix="/api/v1")
app.include_router(ai_healthcare_router, prefix="/api/v1")
app.include_router(reminder_router, prefix="/api/v1")
app.include_router(education_router, prefix="/api/v1")
app.include_router(emergency_router, prefix="/api/v1")
app.include_router(voice_router, prefix="/api/v1")
app.include_router(worker_router, prefix="/api/v1")
app.include_router(worker_admin_router, prefix="/api/v1")
app.include_router(appointments_router, prefix="/api/v1")
app.include_router(facilities_router, prefix="/api/v1")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "ArogyaMitra API is running", "version": "1.0.0"}
