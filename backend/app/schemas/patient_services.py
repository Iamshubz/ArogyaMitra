from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

ReminderStatus = Literal["scheduled", "taken", "skipped", "missed", "cancelled"]


class ReminderCreate(BaseModel):
    patient_id: Optional[int] = None
    medication_name: str = Field(min_length=1, max_length=200)
    dosage: str = Field(min_length=1, max_length=120)
    instructions: str = Field(min_length=1, max_length=2000)
    scheduled_at: datetime
    end_at: Optional[datetime] = None
    repeat_days: str = Field(default="daily", max_length=60)
    timezone: str = Field(default="Asia/Kolkata", max_length=60)
    caregiver_consent: bool = False
    caregiver_phone: Optional[str] = Field(default=None, max_length=30)
    prescription_id: Optional[int] = None


class ReminderResponse(ReminderCreate):
    id: int
    patient_id: int
    created_by_id: int
    status: ReminderStatus
    delivery_status: str
    taken_at: Optional[datetime]
    notification_attempts: int = 0
    last_notification_at: Optional[datetime] = None


class DoseLogCreate(BaseModel):
    scheduled_for: datetime
    status: Literal["taken", "skipped", "missed"]
    notes: Optional[str] = Field(default=None, max_length=300)


class DoseLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    reminder_id: int
    patient_id: int
    scheduled_for: datetime
    status: str
    notes: Optional[str]
    recorded_at: datetime


class BookmarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    content_id: int


class FacilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    facility_type: str
    phone_number: Optional[str]
    address: str
    region: Optional[str]
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    services: Optional[str] = None
    emergency_available: Optional[bool] = None
    is_verified: bool


class FacilityCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    facility_type: str = Field(min_length=2, max_length=80)
    phone_number: Optional[str] = Field(default=None, max_length=30)
    address: str = Field(min_length=2, max_length=300)
    region: Optional[str] = Field(default=None, max_length=120)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    services: Optional[str] = Field(default=None, max_length=500)
    emergency_available: Optional[bool] = None
    is_verified: bool = True


class PersonalEmergencyContactCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    relationship: Optional[str] = Field(default=None, max_length=80)
    phone_number: str = Field(min_length=3, max_length=30)
    is_primary: bool = False


class PersonalEmergencyContactResponse(PersonalEmergencyContactCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int


class VoiceCapabilitiesResponse(BaseModel):
    speech_recognition: bool
    speech_synthesis: bool
    supported_languages: list[str]
    fallback: str


class VoiceSynthesisRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    language: str = Field(default="en", min_length=2, max_length=10)


class VoiceSynthesisResponse(BaseModel):
    text: str
    language: str
    provider: str
    audio_available: bool
    message: str
