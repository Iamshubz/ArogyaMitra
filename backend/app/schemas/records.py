from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PrescriptionCreate(BaseModel):
    patient_id: int
    medication_name: str = Field(min_length=1, max_length=200)
    dosage: str = Field(min_length=1, max_length=120)
    instructions: str = Field(min_length=1, max_length=2000)
    prescription_date: date
    document_id: Optional[int] = None
    frequency: Optional[str] = Field(default=None, max_length=100)
    duration: Optional[str] = Field(default=None, max_length=100)
    timing: Optional[str] = Field(default=None, max_length=100)
    clinician_name: Optional[str] = Field(default=None, max_length=160)
    follow_up_date: Optional[date] = None
    warnings: Optional[str] = Field(default=None, max_length=1000)
    verified_by_user: bool = False


class PrescriptionResponse(PrescriptionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    healthcare_worker_id: int


class MedicalReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    title: str
    report_type: str
    report_date: date
    description: Optional[str]
    document_id: int


class DischargeSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    discharge_date: date
    facility_name: Optional[str]
    document_id: int


class MedicalHistoryCreate(BaseModel):
    patient_id: Optional[int] = None
    category: str = Field(min_length=2, max_length=50)
    title: str = Field(min_length=2, max_length=200)
    details: Optional[str] = Field(default=None, max_length=2000)
    recorded_date: date


class MedicalHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_id: int
    created_by_id: int
    category: str
    title: str
    details: Optional[str]
    recorded_date: date


class ContentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    category: str = Field(min_length=1, max_length=80)
    language_code: str = Field(min_length=2, max_length=10)
    body: str = Field(min_length=1)
    publication_date: date
    status: str = Field(default="published", max_length=20)
    source_name: Optional[str] = Field(default=None, max_length=200)
    source_url: Optional[str] = Field(default=None, max_length=500)
    translation_status: str = Field(default="human", max_length=20)
    reviewed_by: Optional[str] = Field(default=None, max_length=160)
    is_symptom_guide: bool = False


class ContentResponse(ContentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    author_id: int
