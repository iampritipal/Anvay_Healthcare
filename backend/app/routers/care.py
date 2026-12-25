"""
care.py — Home Routine, Timeline, Conflicts, Active Meds, & Multi-Lab Trends APIs.

Every endpoint enforces JWT + granular RBAC permissions:
- `GET /medications/active` -> checks `can_view_meds`
- `GET /conflicts`          -> checks `can_view_conflicts`
- `GET /labs/trends`        -> checks `can_view_labs` (+ hides private docs)
- `GET /timeline`           -> hides `is_private=True` docs from restricted caregivers
"""

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ActiveMedication,
    Conflict,
    Document,
    ExtractedItem,
    SymptomLog,
    User,
)
from app.schemas import (
    ActiveMedicationResponse,
    ConflictResponse,
    ConflictStatusUpdate,
    HomeTodayResponse,
    LabTrendResponse,
    TimelineEntryResponse,
)
from app.security import authorize_patient_access, get_current_user
from app.services.conflict_engine import detect_missing_chronic_meds, evaluate_medication_conflicts
from app.services.lab_trends import compute_lab_trends

router = APIRouter(tags=["Care, Conflicts & Trends"])

SCHEDULE_BUCKET_ORDER = [
    "morning_before_food",
    "morning_after_food",
    "afternoon_before_food",
    "afternoon_after_food",
    "night_before_food",
    "night_after_food",
    "night_bedtime",
    "as_needed",
    "weekly",
    "unparsed",
]


def _format_med(m: ActiveMedication) -> ActiveMedicationResponse:
    return ActiveMedicationResponse(
        id=m.id,
        patient_id=m.patient_id,
        source_item_id=m.source_item_id,
        source_document_id=m.source_document_id,
        brand_name=m.brand_name,
        generic_salt=m.generic_salt,
        drug_class=m.drug_class,
        dosage=m.dosage,
        frequency_raw=m.frequency_raw,
        schedule_buckets=json.loads(m.schedule_buckets_json or "[]"),
        plain_instructions=m.plain_instructions,
        is_chronic=m.is_chronic,
        is_active=m.is_active,
        is_unknown_salt=m.is_unknown_salt,
        start_date=m.start_date,
    )


def _format_conflict(c: Conflict) -> ConflictResponse:
    return ConflictResponse(
        id=c.id,
        patient_id=c.patient_id,
        doc_a_id=c.doc_a_id,
        doc_b_id=c.doc_b_id,
        conflict_type=c.conflict_type,
        severity=c.severity,
        title=c.title,
        explanation=c.explanation,
        doctor_question=c.doctor_question,
        status=c.status,
        created_at=c.created_at,
    )


def _can_see_private(current_user: User, permission) -> bool:
    if current_user.role == "patient":
        return True
    return bool(permission and permission.can_view_private_docs)


# ---------------------------------------------------------------------------
# ACTIVE MEDICATIONS
# ---------------------------------------------------------------------------
@router.get("/medications/active", response_model=list[ActiveMedicationResponse])
def list_active_medications(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(
        db,
        current_user,
        patient_id,
        required_permission="can_view_meds" if current_user.role == "caregiver" else None,
    )
    meds = (
        db.query(ActiveMedication)
        .filter(ActiveMedication.patient_id == target_patient_id, ActiveMedication.is_active == True)  # noqa: E712
        .order_by(ActiveMedication.id.asc())
        .all()
    )

    if not _can_see_private(current_user, permission):
        visible: list[ActiveMedication] = []
        for m in meds:
            if m.source_document_id:
                doc = db.query(Document).filter(Document.id == m.source_document_id).first()
                if doc and doc.is_private:
                    continue
            visible.append(m)
        meds = visible

    return [_format_med(m) for m in meds]


# ---------------------------------------------------------------------------
# HOME / TODAY DASHBOARD
# ---------------------------------------------------------------------------
@router.get("/home/today", response_model=HomeTodayResponse)
def get_home_today(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, patient_id)
    include_private = _can_see_private(current_user, permission)

    # Pending items awaiting human verification
    pending_q = (
        db.query(ExtractedItem)
        .join(Document, ExtractedItem.document_id == Document.id)
        .filter(Document.patient_id == target_patient_id, ExtractedItem.verification_status == "pending")
    )
    if not include_private:
        pending_q = pending_q.filter(Document.is_private == False)  # noqa: E712
    pending_count = pending_q.count()

    # Daily routine grouped by bucket
    routine: dict[str, list[dict]] = {b: [] for b in SCHEDULE_BUCKET_ORDER}
    allow_meds = current_user.role == "patient" or bool(permission and permission.can_view_meds)
    if allow_meds:
        meds = (
            db.query(ActiveMedication)
            .filter(ActiveMedication.patient_id == target_patient_id, ActiveMedication.is_active == True)  # noqa: E712
            .all()
        )
        for m in meds:
            if not include_private and m.source_document_id:
                src = db.query(Document).filter(Document.id == m.source_document_id).first()
                if src and src.is_private:
                    continue
            buckets = json.loads(m.schedule_buckets_json or "[]") or ["unparsed"]
            entry = {
                "id": m.id,
                "brand_name": m.brand_name,
                "generic_salt": m.generic_salt,
                "dosage": m.dosage,
                "plain_instructions": m.plain_instructions,
                "source_document_id": m.source_document_id,
                "is_unknown_salt": m.is_unknown_salt,
            }
            for b in buckets:
                routine.setdefault(b, []).append(entry)

    # Remove empty buckets so mobile UI stays clean
    non_empty_routine = {k: v for k, v in routine.items() if v}

    # Confirmed follow-ups
    fu_q = (
        db.query(ExtractedItem, Document)
        .join(Document, ExtractedItem.document_id == Document.id)
        .filter(
            Document.patient_id == target_patient_id,
            ExtractedItem.item_type == "follow_up",
            ExtractedItem.verification_status.in_(("confirmed", "edited")),
        )
    )
    if not include_private:
        fu_q = fu_q.filter(Document.is_private == False)  # noqa: E712
    follow_ups = [
        {
            "item_id": item.id,
            "document_id": doc.id,
            "document_title": doc.title,
            "doc_date": doc.doc_date.isoformat(),
            **json.loads(item.structured_json or "{}"),
            "source_quote": item.source_quote,
        }
        for item, doc in fu_q.order_by(Document.doc_date.desc()).all()
    ]

    # Active conflicts summary
    allow_conflicts = current_user.role == "patient" or bool(permission and permission.can_view_conflicts)
    active_conflicts: list[ConflictResponse] = []
    if allow_conflicts:
        c_rows = (
            db.query(Conflict)
            .filter(
                Conflict.patient_id == target_patient_id,
                Conflict.status.in_(("unresolved", "on_visit_card")),
            )
            .order_by(Conflict.created_at.desc())
            .all()
        )
        active_conflicts = [_format_conflict(c) for c in c_rows]

    return HomeTodayResponse(
        pending_verification_count=pending_count,
        unresolved_conflict_count=len(active_conflicts),
        routine_buckets=non_empty_routine,
        follow_ups=follow_ups,
        active_conflicts=active_conflicts,
    )


# ---------------------------------------------------------------------------
# UNIFIED CHRONOLOGICAL TIMELINE
# ---------------------------------------------------------------------------
@router.get("/timeline", response_model=list[TimelineEntryResponse])
def get_timeline(
    patient_id: Optional[int] = Query(default=None),
    entry_type: Optional[str] = Query(default=None, description="prescription | lab_report | discharge | verbal_note | symptom"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, patient_id)
    include_private = _can_see_private(current_user, permission)

    entries: list[TimelineEntryResponse] = []

    if entry_type != "symptom":
        doc_q = db.query(Document).filter(Document.patient_id == target_patient_id)
        if entry_type:
            doc_q = doc_q.filter(Document.doc_type == entry_type)
        if not include_private:
            doc_q = doc_q.filter(Document.is_private == False)  # noqa: E712

        for doc in doc_q.all():
            item_count = len(doc.extracted_items)
            pending_count = sum(1 for i in doc.extracted_items if i.verification_status == "pending")
            entries.append(
                TimelineEntryResponse(
                    entry_id=f"doc-{doc.id}",
                    entry_type=doc.doc_type,
                    title=doc.title,
                    subtitle=doc.source_name or doc.doc_type.replace("_", " ").title(),
                    event_date=doc.doc_date.isoformat(),
                    is_private=doc.is_private,
                    is_urgent=False,
                    badge=f"{pending_count} pending" if pending_count else f"{item_count} items",
                    document_id=doc.id,
                )
            )

    if entry_type is None or entry_type == "symptom":
        sym_rows = db.query(SymptomLog).filter(SymptomLog.patient_id == target_patient_id).all()
        for sym in sym_rows:
            entries.append(
                TimelineEntryResponse(
                    entry_id=f"sym-{sym.id}",
                    entry_type="symptom",
                    title=sym.symptom_text[:100],
                    subtitle="Urgent Red-Flag Check-In" if sym.is_red_flag else "Symptom Log",
                    event_date=sym.created_at.date().isoformat(),
                    is_private=False,
                    is_urgent=sym.is_red_flag,
                    badge="URGENT" if sym.is_red_flag else "Logged",
                    document_id=None,
                )
            )

    entries.sort(key=lambda e: (e.event_date, e.entry_id), reverse=True)
    return entries


# ---------------------------------------------------------------------------
# CONFLICTS & ALLERGY ALERTS
# ---------------------------------------------------------------------------
@router.get("/conflicts", response_model=list[ConflictResponse])
def list_conflicts(
    patient_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(
        db,
        current_user,
        patient_id,
        required_permission="can_view_conflicts" if current_user.role == "caregiver" else None,
    )
    query = db.query(Conflict).filter(Conflict.patient_id == target_patient_id)
    if status_filter:
        query = query.filter(Conflict.status == status_filter)
    rows = query.order_by(Conflict.created_at.desc()).all()
    return [_format_conflict(c) for c in rows]


@router.patch("/conflicts/{conflict_id}", response_model=ConflictResponse)
def update_conflict_status(
    conflict_id: int,
    payload: ConflictStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conflict = db.query(Conflict).filter(Conflict.id == conflict_id).first()
    if not conflict:
        raise HTTPException(status_code=404, detail="Conflict alert not found.")

    authorize_patient_access(
        db,
        current_user,
        conflict.patient_id,
        required_permission="can_view_conflicts" if current_user.role == "caregiver" else None,
    )
    conflict.status = payload.status
    db.commit()
    db.refresh(conflict)
    return _format_conflict(conflict)


@router.post("/conflicts/recheck", response_model=list[ConflictResponse])
def recheck_all_conflicts(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(
        db,
        current_user,
        patient_id,
        required_permission="can_view_conflicts" if current_user.role == "caregiver" else None,
    )
    active_meds = (
        db.query(ActiveMedication)
        .filter(ActiveMedication.patient_id == target_patient_id, ActiveMedication.is_active == True)  # noqa: E712
        .all()
    )
    for m in active_meds:
        evaluate_medication_conflicts(db, m)

    rx_docs = (
        db.query(Document)
        .filter(
            Document.patient_id == target_patient_id,
            Document.doc_type.in_(("prescription", "discharge")),
        )
        .order_by(Document.doc_date.asc())
        .all()
    )
    for d in rx_docs:
        detect_missing_chronic_meds(db, d.id)

    rows = (
        db.query(Conflict)
        .filter(Conflict.patient_id == target_patient_id)
        .order_by(Conflict.created_at.desc())
        .all()
    )
    return [_format_conflict(c) for c in rows]


# ---------------------------------------------------------------------------
# MULTI-LAB TREND TRACKER
# ---------------------------------------------------------------------------
@router.get("/labs/trends", response_model=list[LabTrendResponse])
def get_lab_trends(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(
        db,
        current_user,
        patient_id,
        required_permission="can_view_labs" if current_user.role == "caregiver" else None,
    )
    include_private = _can_see_private(current_user, permission)
    trends = compute_lab_trends(db, target_patient_id, include_private=include_private)
    return [LabTrendResponse(**t) for t in trends]
