from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class PatientSummary(BaseModel):
    id: int
    full_name: str
    email: str
    phone_number: Optional[str]
    preferred_language: str


class FollowUpCreate(BaseModel):
    patient_id: int
    due_at: datetime
    notes: str = Field(min_length=1, max_length=2000)


class FollowUpResponse(FollowUpCreate):
    id: int
    worker_id: int
    status: Literal["scheduled", "completed", "missed"]
    completed_at: Optional[datetime]


class AnalyticsResponse(BaseModel):
    users: int
    patients: int
    doctors: int = 0
    healthcare_workers: int
    pending_approvals: int = 0
    active_users: int
    documents: int
    documents_processed: int = 0
    translations: int
    follow_ups: int
    published_content: int
    active_reminders: int = 0
    appointments_total: int = 0
    appointments_by_status: dict[str, int] = {}
    documents_by_category: dict[str, int] = {}
    language_distribution: dict[str, int] = {}
    adherence_summary: dict[str, int] = {}
    ai_requests_total: int = 0
    registrations_by_date: list[dict[str, object]] = []
    notifications_total: int = 0


class SystemMonitoringResponse(BaseModel):
    api_status: str
    database_status: str
    ai_provider: str
    ai_configured: bool = False
    storage_provider: str
    scheduler_status: dict[str, object] = {}
    notifications: dict[str, object] = {}
    metrics: dict[str, object] = {}
