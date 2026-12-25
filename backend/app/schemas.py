"""
schemas.py — Pydantic models for validating API requests and responses.

Why Pydantic?
FastAPI uses these classes to automatically reject bad input, document every
endpoint in `/docs`, and guarantee clean JSON responses.
"""

import re
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------------------------------------------------------------------------
# AUTH
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["patient", "caregiver"] = "patient"
    preferred_lang: Literal["en", "hi", "gu"] = "en"

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please provide a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please provide a valid email address.")
        return cleaned


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    preferred_lang: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------------------------------------------------------------------------
# PATIENT SAFETY PROFILE
# ---------------------------------------------------------------------------
class PatientProfileUpdate(BaseModel):
    age: Optional[int] = Field(default=None, ge=0, le=130)
    chronic_conditions: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    emergency_contact_name: Optional[str] = Field(default=None, max_length=120)
    emergency_contact_phone: Optional[str] = Field(default=None, max_length=30)


class PatientProfileResponse(BaseModel):
    patient_id: int
    age: Optional[int] = None
    chronic_conditions: list[str]
    allergies: list[str]
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    updated_at: datetime


# ---------------------------------------------------------------------------
# CAREGIVER PERMISSIONS (RBAC)
# ---------------------------------------------------------------------------
class CaregiverPermissionUpdate(BaseModel):
    caregiver_email: str
    can_view_meds: bool = True
    can_view_labs: bool = True
    can_view_conflicts: bool = True
    can_view_private_docs: bool = False
    can_upload_verify: bool = True


class CaregiverPermissionResponse(BaseModel):
    id: int
    patient_id: int
    caregiver_id: int
    caregiver_name: str
    caregiver_email: str
    can_view_meds: bool
    can_view_labs: bool
    can_view_conflicts: bool
    can_view_private_docs: bool
    can_upload_verify: bool
    updated_at: datetime


# ---------------------------------------------------------------------------
# DRUG CATALOG SEARCH
# ---------------------------------------------------------------------------
class DrugCatalogItem(BaseModel):
    brand_name: str
    generic_salt: str
    drug_class: str
    therapeutic_area: str
    is_chronic_common: bool
    allergy_group: Optional[str] = None

    model_config = {"from_attributes": True}
