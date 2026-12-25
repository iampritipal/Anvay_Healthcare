"""
schemas.py — Pydantic models for validating API requests and responses.

Why Pydantic?
FastAPI uses these classes to automatically reject bad input, document every
endpoint in `/docs`, and guarantee clean JSON responses.
"""

import re
from datetime import date, datetime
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


# ---------------------------------------------------------------------------
# PHASE 2: DOCUMENTS, VERBAL NOTES, & VERIFICATION QUEUE
# ---------------------------------------------------------------------------
class ExtractedItemResponse(BaseModel):
    id: int
    document_id: int
    item_type: str
    structured: dict
    source_quote: Optional[str] = None
    confidence: float
    needs_verification: bool
    verification_status: str
    verified_at: Optional[datetime] = None


class PendingItemResponse(ExtractedItemResponse):
    document_title: str
    doc_type: str
    doc_date: date
    has_file: bool


class DocumentSummaryResponse(BaseModel):
    id: int
    patient_id: int
    title: str
    doc_type: str
    doc_date: date
    source_name: Optional[str] = None
    mime_type: Optional[str] = None
    is_private: bool
    status: str
    has_file: bool
    item_count: int
    pending_count: int
    created_at: datetime


class DocumentDetailResponse(DocumentSummaryResponse):
    raw_text: Optional[str] = None
    items: list[ExtractedItemResponse]
    redactions_applied: dict[str, int] = Field(default_factory=dict)


class VerbalNoteRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    note_text: str = Field(..., min_length=5, max_length=5000)
    doc_date: Optional[str] = None
    source_name: Optional[str] = None
    is_private: bool = False
    patient_id: Optional[int] = None


class DocumentPrivacyUpdate(BaseModel):
    is_private: bool


class VerifyItemRequest(BaseModel):
    action: Literal["confirm", "edit", "reject"]
    updated_structured: Optional[dict] = None


# ---------------------------------------------------------------------------
# PHASE 3: ACTIVE MEDS, HOME ROUTINE, TIMELINE, CONFLICTS, & LAB TRENDS
# ---------------------------------------------------------------------------
class ActiveMedicationResponse(BaseModel):
    id: int
    patient_id: int
    source_item_id: Optional[int] = None
    source_document_id: Optional[int] = None
    brand_name: str
    generic_salt: Optional[str] = None
    drug_class: Optional[str] = None
    dosage: Optional[str] = None
    frequency_raw: Optional[str] = None
    schedule_buckets: list[str]
    plain_instructions: Optional[str] = None
    is_chronic: bool
    is_active: bool
    is_unknown_salt: bool
    start_date: Optional[date] = None


class ConflictResponse(BaseModel):
    id: int
    patient_id: int
    doc_a_id: Optional[int] = None
    doc_b_id: Optional[int] = None
    conflict_type: str
    severity: str
    title: str
    explanation: str
    doctor_question: str
    status: str
    created_at: datetime


class ConflictStatusUpdate(BaseModel):
    status: Literal["unresolved", "on_visit_card", "resolved"]


class HomeTodayResponse(BaseModel):
    pending_verification_count: int
    unresolved_conflict_count: int
    routine_buckets: dict[str, list[dict]]
    follow_ups: list[dict]
    active_conflicts: list[ConflictResponse]


class TimelineEntryResponse(BaseModel):
    entry_id: str
    entry_type: str
    title: str
    subtitle: str
    event_date: str
    is_private: bool
    is_urgent: bool
    badge: str
    document_id: Optional[int] = None


class LabTrendResponse(BaseModel):
    test_name: str
    unit: str
    reference_range: str
    latest_value: str
    latest_date: str
    latest_range_status: str
    delta_value: Optional[float] = None
    delta_summary: Optional[str] = None
    doctor_question: str
    readings: list[dict]


# ---------------------------------------------------------------------------
# PHASE 4: SYMPTOMS, RED-FLAG ALERTS, Q&A, VISIT CARD, & CAREGIVER DASHBOARD
# ---------------------------------------------------------------------------
class SymptomLogCreate(BaseModel):
    symptom_text: str = Field(..., min_length=2, max_length=1000)
    lang: Optional[Literal["en", "hi", "gu"]] = None
    patient_id: Optional[int] = None


class SymptomLogResponse(BaseModel):
    id: int
    patient_id: int
    symptom_text: str
    is_red_flag: bool
    matched_rule: Optional[str] = None
    caregiver_alert_sent: bool
    severity: str
    guidance: str
    emergency_numbers: list[str]
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    created_at: datetime


class QARequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    lang: Optional[Literal["en", "hi", "gu"]] = None
    patient_id: Optional[int] = None


class QAResponse(BaseModel):
    answer: str
    is_red_flag: bool
    matched_rule: Optional[str] = None
    language: str
    citations: list[dict]
    disclaimer: str
    used_fallback: bool


class LabExplainRequest(BaseModel):
    lang: Optional[Literal["en", "hi", "gu"]] = None


class LabExplainResponse(BaseModel):
    item_id: int
    test_name: str
    value: str
    unit: str
    reference_range: str
    language: str
    explanation: str
    source: dict
    used_fallback: bool


class VisitCardResponse(BaseModel):
    generated_at: datetime
    patient_name: str
    age: Optional[int] = None
    chronic_conditions: list[str]
    allergies: list[str]
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    active_medications: list[dict]
    unresolved_conflicts: list[dict]
    key_lab_changes: list[dict]
    recent_symptoms: list[dict]
    suggested_doctor_questions: list[str]


class CaregiverDashboardResponse(BaseModel):
    patient_id: int
    patient_name: str
    permissions: dict
    urgent_alerts: list[dict]
    pending_verification_count: int
    hidden_private_doc_count: int
    active_medications: list[dict]
    unresolved_conflicts: list[dict]
    lab_trends: list[dict]
