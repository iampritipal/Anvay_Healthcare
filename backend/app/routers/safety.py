"""
safety.py — Symptom Check-In, Red-Flag Alerts, Grounded Q&A, Lab Explainer,
            1-Page Doctor Visit Card, and Scoped Caregiver Dashboard APIs.
"""

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ActiveMedication,
    Conflict,
    Document,
    ExtractedItem,
    PatientProfile,
    SymptomLog,
    User,
)
from app.schemas import (
    CaregiverDashboardResponse,
    LabExplainRequest,
    LabExplainResponse,
    QARequest,
    QAResponse,
    SymptomLogCreate,
    SymptomLogResponse,
    VisitCardResponse,
)
from app.security import authorize_patient_access, get_current_user
from app.services.lab_trends import compute_lab_trends
from app.services.qa_service import answer_grounded_question, explain_lab_item_plain
from app.services.red_flag_engine import check_red_flag_symptom

router = APIRouter(tags=["Safety, Q&A, Visit Card & Caregiver"])


def _can_see_private(current_user: User, permission) -> bool:
    return current_user.role == "patient" or bool(permission and permission.can_view_private_docs)


# ---------------------------------------------------------------------------
# SYMPTOM CHECK-IN & RED-FLAG CAREGIVER ESCALATION
# ---------------------------------------------------------------------------
@router.post("/symptoms/log", response_model=SymptomLogResponse, status_code=status.HTTP_201_CREATED)
def log_symptom(
    payload: SymptomLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(db, current_user, payload.patient_id)
    lang = payload.lang or current_user.preferred_lang or "en"

    # Deterministic safety check FIRST (never delegated to an LLM!)
    check = check_red_flag_symptom(payload.symptom_text, lang=lang)

    log_row = SymptomLog(
        patient_id=target_patient_id,
        symptom_text=payload.symptom_text.strip(),
        is_red_flag=check.is_red_flag,
        matched_rule=check.matched_rule,
        caregiver_alert_sent=check.is_red_flag,
    )
    db.add(log_row)
    db.commit()
    db.refresh(log_row)

    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == target_patient_id).first()

    return SymptomLogResponse(
        id=log_row.id,
        patient_id=log_row.patient_id,
        symptom_text=log_row.symptom_text,
        is_red_flag=log_row.is_red_flag,
        matched_rule=log_row.matched_rule,
        caregiver_alert_sent=log_row.caregiver_alert_sent,
        severity=check.severity,
        guidance=check.guidance,
        emergency_numbers=check.emergency_numbers,
        emergency_contact_name=profile.emergency_contact_name if profile else None,
        emergency_contact_phone=profile.emergency_contact_phone if profile else None,
        created_at=log_row.created_at,
    )


@router.get("/symptoms", response_model=list[SymptomLogResponse])
def list_symptoms(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(db, current_user, patient_id)
    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == target_patient_id).first()
    rows = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == target_patient_id)
        .order_by(SymptomLog.created_at.desc())
        .all()
    )
    result: list[SymptomLogResponse] = []
    for r in rows:
        check = check_red_flag_symptom(r.symptom_text, lang=current_user.preferred_lang or "en")
        result.append(
            SymptomLogResponse(
                id=r.id,
                patient_id=r.patient_id,
                symptom_text=r.symptom_text,
                is_red_flag=r.is_red_flag,
                matched_rule=r.matched_rule,
                caregiver_alert_sent=r.caregiver_alert_sent,
                severity="urgent" if r.is_red_flag else "normal",
                guidance=check.guidance,
                emergency_numbers=["108", "112"] if r.is_red_flag else [],
                emergency_contact_name=profile.emergency_contact_name if profile else None,
                emergency_contact_phone=profile.emergency_contact_phone if profile else None,
                created_at=r.created_at,
            )
        )
    return result


# ---------------------------------------------------------------------------
# MULTILINGUAL GROUNDED Q&A
# ---------------------------------------------------------------------------
@router.post("/qa/ask", response_model=QAResponse)
def ask_qa(
    payload: QARequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, payload.patient_id)
    lang = payload.lang or current_user.preferred_lang or "en"

    res = answer_grounded_question(
        db=db,
        patient_id=target_patient_id,
        question=payload.question,
        lang=lang,
        include_private=_can_see_private(current_user, permission),
        allow_meds=current_user.role == "patient" or bool(permission and permission.can_view_meds),
        allow_labs=current_user.role == "patient" or bool(permission and permission.can_view_labs),
        allow_conflicts=current_user.role == "patient" or bool(permission and permission.can_view_conflicts),
    )
    return QAResponse(**res)


# ---------------------------------------------------------------------------
# PLAIN-LANGUAGE LAB EXPLAINER
# ---------------------------------------------------------------------------
@router.post("/labs/{item_id}/explain", response_model=LabExplainResponse)
def explain_lab(
    item_id: int,
    payload: LabExplainRequest = LabExplainRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(ExtractedItem).filter(ExtractedItem.id == item_id).first()
    if not item or item.item_type != "lab_result":
        raise HTTPException(status_code=404, detail="Lab result item not found.")

    doc = db.query(Document).filter(Document.id == item.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Parent lab report not found.")

    if current_user.role == "caregiver":
        req_perm = "can_view_private_docs" if doc.is_private else "can_view_labs"
        authorize_patient_access(db, current_user, doc.patient_id, required_permission=req_perm)
    else:
        authorize_patient_access(db, current_user, doc.patient_id)

    lang = payload.lang or current_user.preferred_lang or "en"
    res = explain_lab_item_plain(item, doc, lang=lang)
    return LabExplainResponse(**res)


# ---------------------------------------------------------------------------
# AUTO-GENERATED 1-PAGE "DOCTOR VISIT CARD" (Zero Prompting!)
# ---------------------------------------------------------------------------
@router.get("/visit-card", response_model=VisitCardResponse)
def get_visit_card(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, patient_id)
    include_private = _can_see_private(current_user, permission)

    patient = db.query(User).filter(User.id == target_patient_id).first()
    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == target_patient_id).first()

    # 1. Active confirmed medications
    meds_out: list[dict] = []
    if current_user.role == "patient" or bool(permission and permission.can_view_meds):
        meds = (
            db.query(ActiveMedication)
            .filter(ActiveMedication.patient_id == target_patient_id, ActiveMedication.is_active == True)  # noqa: E712
            .order_by(ActiveMedication.id.asc())
            .all()
        )
        for m in meds:
            src_doc = db.query(Document).filter(Document.id == m.source_document_id).first() if m.source_document_id else None
            if src_doc and src_doc.is_private and not include_private:
                continue
            meds_out.append(
                {
                    "brand_name": m.brand_name,
                    "generic_salt": m.generic_salt,
                    "dosage": m.dosage,
                    "plain_instructions": m.plain_instructions,
                    "source_document_id": m.source_document_id,
                    "source_title": src_doc.title if src_doc else None,
                    "source_date": src_doc.doc_date.isoformat() if src_doc else None,
                }
            )

    # 2. Unresolved / Visit-Card conflicts + questions
    conflicts_out: list[dict] = []
    doctor_questions: list[str] = []
    if current_user.role == "patient" or bool(permission and permission.can_view_conflicts):
        c_rows = (
            db.query(Conflict)
            .filter(Conflict.patient_id == target_patient_id, Conflict.status.in_(("unresolved", "on_visit_card")))
            .order_by(Conflict.severity.asc(), Conflict.created_at.desc())
            .all()
        )
        for c in c_rows:
            conflicts_out.append(
                {
                    "id": c.id,
                    "conflict_type": c.conflict_type,
                    "severity": c.severity,
                    "title": c.title,
                    "explanation": c.explanation,
                    "doctor_question": c.doctor_question,
                    "doc_a_id": c.doc_a_id,
                    "doc_b_id": c.doc_b_id,
                }
            )
            if c.doctor_question:
                doctor_questions.append(c.doctor_question)

    # 3. Key Lab Trends
    lab_changes: list[dict] = []
    if current_user.role == "patient" or bool(permission and permission.can_view_labs):
        trends = compute_lab_trends(db, target_patient_id, include_private=include_private)
        for t in trends:
            lab_changes.append(
                {
                    "test_name": t["test_name"],
                    "latest_value": t["latest_value"],
                    "unit": t["unit"],
                    "reference_range": t["reference_range"],
                    "latest_date": t["latest_date"],
                    "latest_range_status": t["latest_range_status"],
                    "delta_summary": t["delta_summary"],
                }
            )
            if t["latest_range_status"] in ("above_range", "below_range"):
                doctor_questions.append(t["doctor_question"])

    # 4. Recent Symptom Logs
    sym_rows = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == target_patient_id)
        .order_by(SymptomLog.created_at.desc())
        .limit(8)
        .all()
    )
    recent_symptoms = [
        {
            "id": s.id,
            "symptom_text": s.symptom_text,
            "is_red_flag": s.is_red_flag,
            "date": s.created_at.date().isoformat(),
        }
        for s in sym_rows
    ]

    return VisitCardResponse(
        generated_at=datetime.now(timezone.utc),
        patient_name=patient.name if patient else "Patient",
        age=profile.age if profile else None,
        chronic_conditions=json.loads(profile.chronic_conditions_json or "[]") if profile else [],
        allergies=json.loads(profile.allergies_json or "[]") if profile else [],
        emergency_contact_name=profile.emergency_contact_name if profile else None,
        emergency_contact_phone=profile.emergency_contact_phone if profile else None,
        active_medications=meds_out,
        unresolved_conflicts=conflicts_out,
        key_lab_changes=lab_changes,
        recent_symptoms=recent_symptoms,
        suggested_doctor_questions=doctor_questions[:8],
    )


# ---------------------------------------------------------------------------
# SCOPED CAREGIVER DASHBOARD (Live Alerts + Permission-Enforced Data)
# ---------------------------------------------------------------------------
@router.get("/caregiver/dashboard", response_model=CaregiverDashboardResponse)
def get_caregiver_dashboard(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, patient_id)
    patient = db.query(User).filter(User.id == target_patient_id).first()
    include_private = _can_see_private(current_user, permission)

    perms_dict = {
        "can_view_meds": True if current_user.role == "patient" else bool(permission.can_view_meds),
        "can_view_labs": True if current_user.role == "patient" else bool(permission.can_view_labs),
        "can_view_conflicts": True if current_user.role == "patient" else bool(permission.can_view_conflicts),
        "can_view_private_docs": include_private,
        "can_upload_verify": True if current_user.role == "patient" else bool(permission.can_upload_verify),
    }

    # Live urgent symptom alerts
    urgent_rows = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == target_patient_id, SymptomLog.is_red_flag == True)  # noqa: E712
        .order_by(SymptomLog.created_at.desc())
        .limit(10)
        .all()
    )
    urgent_alerts = [
        {
            "id": u.id,
            "symptom_text": u.symptom_text,
            "matched_rule": u.matched_rule,
            "created_at": u.created_at.isoformat(),
        }
        for u in urgent_rows
    ]

    # Pending verification count (excluding private docs if blocked!)
    pending_q = (
        db.query(ExtractedItem)
        .join(Document, ExtractedItem.document_id == Document.id)
        .filter(Document.patient_id == target_patient_id, ExtractedItem.verification_status == "pending")
    )
    if not include_private:
        pending_q = pending_q.filter(Document.is_private == False)  # noqa: E712
    pending_count = pending_q.count()

    # Hidden private doc count (transparent privacy indicator — never leaks titles!)
    hidden_private_count = (
        db.query(Document)
        .filter(Document.patient_id == target_patient_id, Document.is_private == True)  # noqa: E712
        .count()
        if not include_private
        else 0
    )

    active_meds: list[dict] = []
    if perms_dict["can_view_meds"]:
        meds = (
            db.query(ActiveMedication)
            .filter(ActiveMedication.patient_id == target_patient_id, ActiveMedication.is_active == True)  # noqa: E712
            .all()
        )
        for m in meds:
            src_doc = db.query(Document).filter(Document.id == m.source_document_id).first() if m.source_document_id else None
            if src_doc and src_doc.is_private and not include_private:
                continue
            active_meds.append(
                {
                    "id": m.id,
                    "brand_name": m.brand_name,
                    "generic_salt": m.generic_salt,
                    "dosage": m.dosage,
                    "plain_instructions": m.plain_instructions,
                }
            )

    conflicts_out: list[dict] = []
    if perms_dict["can_view_conflicts"]:
        c_rows = (
            db.query(Conflict)
            .filter(Conflict.patient_id == target_patient_id, Conflict.status != "resolved")
            .order_by(Conflict.created_at.desc())
            .all()
        )
        conflicts_out = [
            {
                "id": c.id,
                "severity": c.severity,
                "conflict_type": c.conflict_type,
                "title": c.title,
                "doctor_question": c.doctor_question,
            }
            for c in c_rows
        ]

    lab_trends: list[dict] = []
    if perms_dict["can_view_labs"]:
        lab_trends = compute_lab_trends(db, target_patient_id, include_private=include_private)

    return CaregiverDashboardResponse(
        patient_id=target_patient_id,
        patient_name=patient.name if patient else "Patient",
        permissions=perms_dict,
        urgent_alerts=urgent_alerts,
        pending_verification_count=pending_count,
        hidden_private_doc_count=hidden_private_count,
        active_medications=active_meds,
        unresolved_conflicts=conflicts_out,
        lab_trends=lab_trends,
    )
