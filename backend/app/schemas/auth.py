from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["patient", "healthcare_worker", "admin"]


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone_number: Optional[str] = Field(default=None, max_length=30)
    age: Optional[int] = Field(default=None, ge=0, le=130)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = Field(default=None, max_length=300)
    preferred_language: str = Field(default="en", min_length=2, max_length=10)
    role: Literal["patient", "healthcare_worker"] = "patient"
    designation: Optional[str] = Field(default=None, max_length=160)
    facility_name: Optional[str] = Field(default=None, max_length=160)
    specialization: Optional[str] = Field(default=None, max_length=160)
    is_doctor: bool = False
    license_number: Optional[str] = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LanguageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    phone_number: Optional[str]
    role: str
    is_active: bool
    preferred_language: LanguageResponse
    age: Optional[int] = None
    facility_name: Optional[str] = None
    specialization: Optional[str] = None
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    address: Optional[str] = None
    designation: Optional[str] = None
    worker_approved: Optional[bool] = None
    is_doctor: Optional[bool] = None
    approval_status: Optional[str] = None
    license_number: Optional[str] = None
    experience_years: Optional[int] = None
    bio: Optional[str] = None
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    chronic_conditions: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: UserResponse


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone_number: Optional[str] = Field(default=None, max_length=30)
    preferred_language: str = Field(min_length=2, max_length=10)
    age: Optional[int] = Field(default=None, ge=0, le=130)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = Field(default=None, max_length=300)
    blood_group: Optional[str] = Field(default=None, max_length=10)
    allergies: Optional[str] = Field(default=None, max_length=1000)
    chronic_conditions: Optional[str] = Field(default=None, max_length=1000)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=30)
    facility_name: Optional[str] = Field(default=None, max_length=160)
    specialization: Optional[str] = Field(default=None, max_length=160)
    designation: Optional[str] = Field(default=None, max_length=160)
    license_number: Optional[str] = Field(default=None, max_length=100)
    experience_years: Optional[int] = Field(default=None, ge=0, le=80)
    bio: Optional[str] = Field(default=None, max_length=1000)
