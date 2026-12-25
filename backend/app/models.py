"""
models.py — All 8 core relational tables + the `drug_salt_catalog` lookup table.

Golden Rule of Anvay's Data Model:
Every extracted item, active medication, lab result, and conflict links back
to the exact `document_id` it came from — guaranteeing source traceability.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# 1. USERS — Patients and Family Caregivers
# ---------------------------------------------------------------------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(200), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="patient")  # "patient" | "caregiver"
    preferred_lang = Column(String(10), nullable=False, default="en")  # "en" | "hi" | "gu"
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # One-to-one profile (populated for patient accounts)
    profile = relationship("PatientProfile", back_populates="patient", uselist=False)


# ---------------------------------------------------------------------------
# 2. PATIENT PROFILES — Baseline Safety Context (Allergies & Emergency Contact)
# ---------------------------------------------------------------------------
class PatientProfile(Base):
    __tablename__ = "patient_profiles"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    age = Column(Integer, nullable=True)
    chronic_conditions_json = Column(Text, nullable=False, default="[]")  # JSON list of strings
    allergies_json = Column(Text, nullable=False, default="[]")           # JSON list of strings
    emergency_contact_name = Column(String(120), nullable=True)
    emergency_contact_phone = Column(String(30), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    patient = relationship("User", back_populates="profile")


# ---------------------------------------------------------------------------
# 3. CAREGIVER PERMISSIONS — Real Backend RBAC (Granular Access Toggles)
# ---------------------------------------------------------------------------
class CaregiverPermission(Base):
    __tablename__ = "caregiver_permissions"
    __table_args__ = (
        UniqueConstraint("patient_id", "caregiver_id", name="uq_patient_caregiver"),
    )

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    caregiver_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    can_view_meds = Column(Boolean, default=True, nullable=False)
    can_view_labs = Column(Boolean, default=True, nullable=False)
    can_view_conflicts = Column(Boolean, default=True, nullable=False)
    can_view_private_docs = Column(Boolean, default=False, nullable=False)  # Default False for privacy!
    can_upload_verify = Column(Boolean, default=True, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# 4. DOCUMENTS — Prescriptions, Lab Reports, Discharge Summaries, Verbal Notes
# ---------------------------------------------------------------------------
class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    doc_type = Column(String(30), nullable=False)  # prescription | lab_report | discharge | verbal_note
    doc_date = Column(Date, nullable=False)
    source_name = Column(String(160), nullable=True)  # Hospital / Lab / Doctor name
    file_path = Column(String(500), nullable=True)    # Private local file path (never served publicly!)
    mime_type = Column(String(100), nullable=True)
    raw_text = Column(Text, nullable=True)            # Scrubbed/original text for verbal notes or OCR
    is_private = Column(Boolean, default=False, nullable=False)
    status = Column(String(30), default="processed", nullable=False)  # pending | processed | verified
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    extracted_items = relationship(
        "ExtractedItem", back_populates="document", cascade="all, delete-orphan"
    )


# ---------------------------------------------------------------------------
# 5. EXTRACTED ITEMS — AI/OCR Output Waiting for Human Confirmation
# ---------------------------------------------------------------------------
class ExtractedItem(Base):
    __tablename__ = "extracted_items"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    item_type = Column(String(30), nullable=False)  # medication | lab_result | follow_up
    structured_json = Column(Text, nullable=False)  # JSON details (dose, shorthand, lab value, unit, ref_range)
    source_quote = Column(Text, nullable=True)      # Exact line/snippet from original doc (provenance!)
    confidence = Column(Float, nullable=False, default=0.8)  # 0.0 to 1.0
    verification_status = Column(String(20), nullable=False, default="pending")  # pending | confirmed | edited | rejected
    verified_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    document = relationship("Document", back_populates="extracted_items")


# ---------------------------------------------------------------------------
# 6. ACTIVE MEDICATIONS — Confirmed Medicines Powering Routine & Conflict Engine
# ---------------------------------------------------------------------------
class ActiveMedication(Base):
    __tablename__ = "active_medications"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_item_id = Column(Integer, ForeignKey("extracted_items.id", ondelete="SET NULL"), nullable=True)
    source_document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)

    brand_name = Column(String(160), nullable=False)
    generic_salt = Column(String(200), nullable=True)   # Normalized from drug_salt_catalog
    drug_class = Column(String(120), nullable=True)     # e.g., Biguanide, Statin, ARB
    dosage = Column(String(80), nullable=True)          # e.g., "500mg"
    frequency_raw = Column(String(80), nullable=True)   # e.g., "1-0-1 AC"
    schedule_buckets_json = Column(Text, nullable=False, default="[]")  # ["morning_before_food", "night_before_food"]
    plain_instructions = Column(Text, nullable=True)
    is_chronic = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_unknown_salt = Column(Boolean, default=False, nullable=False)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# 7. CONFLICTS — Longitudinal Prescription & Allergy Safety Alerts
# ---------------------------------------------------------------------------
class Conflict(Base):
    __tablename__ = "conflicts"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_a_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    doc_b_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)

    conflict_type = Column(String(40), nullable=False)
    # Types: same_salt_duplicate | class_overlap | dose_change | missing_chronic | allergy_match | unknown_salt
    severity = Column(String(20), nullable=False, default="medium")  # high | medium | info
    title = Column(String(200), nullable=False)
    explanation = Column(Text, nullable=False)
    doctor_question = Column(Text, nullable=False)
    status = Column(String(30), nullable=False, default="unresolved")  # unresolved | on_visit_card | resolved
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# 8. SYMPTOM LOGS — Daily Check-Ins & Deterministic Red-Flag Escalations
# ---------------------------------------------------------------------------
class SymptomLog(Base):
    __tablename__ = "symptom_logs"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    symptom_text = Column(Text, nullable=False)
    is_red_flag = Column(Boolean, default=False, nullable=False)
    matched_rule = Column(String(160), nullable=True)
    caregiver_alert_sent = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# 9. DRUG SALT CATALOG — Indexed Brand -> Generic Salt & Class Lookup Table
# ---------------------------------------------------------------------------
class DrugSaltCatalog(Base):
    __tablename__ = "drug_salt_catalog"

    id = Column(Integer, primary_key=True, index=True)
    brand_name = Column(String(160), unique=True, index=True, nullable=False)
    brand_normalized = Column(String(160), index=True, nullable=False)  # lowercase, stripped
    generic_salt = Column(String(200), index=True, nullable=False)
    drug_class = Column(String(120), index=True, nullable=False)
    therapeutic_area = Column(String(100), nullable=False)  # Diabetes, Cardiac, BP, Thyroid, etc.
    is_chronic_common = Column(Boolean, default=True, nullable=False)
    allergy_group = Column(String(80), nullable=True)  # e.g., "penicillin", "sulfa", "nsaid"
