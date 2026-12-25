"""
conflict_engine.py — Deterministic Longitudinal Prescription & Allergy Safety Engine.

Implements 6 explicit safety rules (pure Python — zero LLM guesswork!):
  1. allergy_match       (high)   — Matches patient's known drug allergies
  2. same_salt_duplicate (high)   — Same active salt across brands (including combo pills!)
  3. class_overlap       (medium) — Two different salts in the same drug class (e.g., two Statins)
  4. dose_change         (medium) — Same salt with a changed dosage strength
  5. missing_chronic     (medium) — Earlier active chronic med missing on a newer same-area Rx
  6. unknown_salt        (info)   — Unrecognized brand; advises manual check instead of guessing

Safety Rule:
Anvay NEVER tells a patient to start, stop, or change a dose. Every conflict
produces an explanation AND a ready-to-ask `doctor_question`.
"""

import json
import re
from typing import Optional

from sqlalchemy.orm import Session

from app.models import ActiveMedication, Conflict, Document, PatientProfile
from app.services.salt_normalizer import NormalizedDrug, normalize_drug_name, split_components


_DOSE_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|iu|ml)?", re.IGNORECASE)

# Map common allergy terms patients write to drug allergy groups & keywords
_ALLERGY_SYNONYMS: dict[str, set[str]] = {
    "penicillin": {"penicillin", "amoxicillin", "ampicillin", "clavulanic"},
    "sulfa": {"sulfa", "sulfonamide", "sulfamethoxazole", "glimepiride", "gliclazide", "furosemide", "torsemide", "hydrochlorothiazide"},
    "nsaid": {"nsaid", "aspirin", "ibuprofen", "diclofenac", "aceclofenac", "painkiller"},
    "cephalosporin": {"cephalosporin", "cefixime", "ceftriaxone", "cefuroxime"},
}


def _extract_dose_signature(dosage: Optional[str]) -> Optional[str]:
    if not dosage:
        return None
    m = _DOSE_NUM_RE.search(dosage)
    if not m:
        return dosage.strip().lower()
    val = m.group(1)
    unit = (m.group(2) or "mg").lower()
    try:
        num = float(val)
        val_str = str(int(num)) if num.is_integer() else str(num)
    except ValueError:
        val_str = val
    return f"{val_str}{unit}"


def _conflict_exists(
    db: Session,
    patient_id: int,
    conflict_type: str,
    title: str,
    doc_a_id: Optional[int],
    doc_b_id: Optional[int],
) -> bool:
    return (
        db.query(Conflict)
        .filter(
            Conflict.patient_id == patient_id,
            Conflict.conflict_type == conflict_type,
            Conflict.title == title,
            Conflict.doc_a_id == doc_a_id,
            Conflict.doc_b_id == doc_b_id,
        )
        .first()
        is not None
    )


def _save_conflict(
    db: Session,
    patient_id: int,
    conflict_type: str,
    severity: str,
    title: str,
    explanation: str,
    doctor_question: str,
    doc_a_id: Optional[int],
    doc_b_id: Optional[int],
) -> Optional[Conflict]:
    if _conflict_exists(db, patient_id, conflict_type, title, doc_a_id, doc_b_id):
        return None
    row = Conflict(
        patient_id=patient_id,
        doc_a_id=doc_a_id,
        doc_b_id=doc_b_id,
        conflict_type=conflict_type,
        severity=severity,
        title=title,
        explanation=explanation,
        doctor_question=doctor_question,
        status="unresolved",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _check_allergy(patient_allergies: list[str], norm: NormalizedDrug) -> Optional[str]:
    salt_low = (norm.generic_salt or norm.query_name or "").lower()
    class_low = (norm.drug_class or "").lower()
    brand_low = (norm.matched_brand or norm.query_name or "").lower()
    allergy_grp = (norm.allergy_group or "").lower()

    for raw_allergy in patient_allergies:
        allergy = raw_allergy.strip().lower()
        if not allergy:
            continue
        keywords = _ALLERGY_SYNONYMS.get(allergy, {allergy})
        if allergy_grp and allergy_grp in keywords:
            return raw_allergy
        for kw in keywords:
            if kw in salt_low or kw in class_low or kw in brand_low:
                return raw_allergy
    return None


def evaluate_medication_conflicts(db: Session, new_med: ActiveMedication) -> list[Conflict]:
    """
    Runs all safety rules for a newly confirmed ActiveMedication against:
      - Patient's known drug allergies
      - All other currently active medications from earlier/different prescriptions
    Returns newly created Conflict rows.
    """
    created: list[Conflict] = []
    patient_id = new_med.patient_id

    norm_new = normalize_drug_name(db, new_med.brand_name)

    # Keep ActiveMedication normalization fields in sync with fuzzy catalog lookup
    if not norm_new.is_unknown_salt:
        new_med.generic_salt = norm_new.generic_salt
        new_med.drug_class = norm_new.drug_class
        new_med.is_unknown_salt = False
        db.commit()
        db.refresh(new_med)
    else:
        new_med.is_unknown_salt = True
        db.commit()
        db.refresh(new_med)

    # Load patient allergies
    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == patient_id).first()
    allergies = json.loads(profile.allergies_json or "[]") if profile else []

    # Rule 1: Allergy Match (highest priority — even check raw name if unknown salt!)
    matched_allergy = _check_allergy(allergies, norm_new)
    if matched_allergy:
        c = _save_conflict(
            db,
            patient_id=patient_id,
            conflict_type="allergy_match",
            severity="high",
            title=f"Allergy Alert: {new_med.brand_name} ({matched_allergy})",
            explanation=(
                f"Your safety profile lists an allergy to '{matched_allergy}', and "
                f"'{new_med.brand_name}' ({norm_new.generic_salt or 'related group'}) "
                f"may trigger a reaction. Do not take this until your doctor confirms."
            ),
            doctor_question=(
                f"My profile lists a {matched_allergy} allergy. Is {new_med.brand_name} "
                f"safe for me, or should it be replaced?"
            ),
            doc_a_id=new_med.source_document_id,
            doc_b_id=None,
        )
        if c:
            created.append(c)

    # Rule 6: Unknown Salt fallback (never silently guess!)
    if norm_new.is_unknown_salt:
        c = _save_conflict(
            db,
            patient_id=patient_id,
            conflict_type="unknown_salt",
            severity="info",
            title=f"Unverified Brand: {new_med.brand_name}",
            explanation=(
                f"'{new_med.brand_name}' was not found in Anvay's verified drug-salt catalog, "
                f"so duplicate-salt checks could not be run automatically."
            ),
            doctor_question=(
                f"Could you confirm the generic salt name of {new_med.brand_name} and verify "
                f"it does not overlap with my existing medicines?"
            ),
            doc_a_id=new_med.source_document_id,
            doc_b_id=None,
        )
        if c:
            created.append(c)
        return created

    # Compare against all OTHER currently active medications
    others = (
        db.query(ActiveMedication)
        .filter(
            ActiveMedication.patient_id == patient_id,
            ActiveMedication.id != new_med.id,
            ActiveMedication.is_active == True,  # noqa: E712
        )
        .all()
    )

    new_salts = set(norm_new.salt_components)
    new_classes = set(norm_new.class_components)
    new_dose = _extract_dose_signature(new_med.dosage)

    for existing in others:
        if existing.is_unknown_salt or not existing.generic_salt:
            continue

        existing_salts = set(split_components(existing.generic_salt))
        existing_classes = set(split_components(existing.drug_class))
        existing_dose = _extract_dose_signature(existing.dosage)

        shared_salts = new_salts & existing_salts
        if shared_salts:
            salt_label = ", ".join(s.title() for s in sorted(shared_salts))
            same_brand = existing.brand_name.strip().lower() == new_med.brand_name.strip().lower()

            # Rule 4: Dose change (same salt, different numeric dosage)
            if existing_dose and new_dose and existing_dose != new_dose:
                c = _save_conflict(
                    db,
                    patient_id=patient_id,
                    conflict_type="dose_change",
                    severity="medium",
                    title=f"Dosage Change: {salt_label} ({existing_dose} → {new_dose})",
                    explanation=(
                        f"'{existing.brand_name}' ({existing_dose}) and '{new_med.brand_name}' ({new_dose}) "
                        f"both contain {salt_label}, but with different strengths. Clarify whether "
                        f"the newer strength replaces the older one."
                    ),
                    doctor_question=(
                        f"Should I take {salt_label} at {new_dose} instead of {existing_dose} now?"
                    ),
                    doc_a_id=existing.source_document_id,
                    doc_b_id=new_med.source_document_id,
                )
                if c:
                    created.append(c)
            # Rule 2: Same-salt duplicate (different brand names OR combo overlap!)
            elif not same_brand or existing.source_document_id != new_med.source_document_id:
                c = _save_conflict(
                    db,
                    patient_id=patient_id,
                    conflict_type="same_salt_duplicate",
                    severity="high",
                    title=f"Duplicate Salt: {salt_label} ({existing.brand_name} & {new_med.brand_name})",
                    explanation=(
                        f"Both '{existing.brand_name}' and '{new_med.brand_name}' contain the same active "
                        f"ingredient ({salt_label}). Taking both together may cause accidental double-dosing."
                    ),
                    doctor_question=(
                        f"Both {existing.brand_name} and {new_med.brand_name} contain {salt_label}. "
                        f"Which one should I continue?"
                    ),
                    doc_a_id=existing.source_document_id,
                    doc_b_id=new_med.source_document_id,
                )
                if c:
                    created.append(c)
            continue

        # Rule 3: Therapeutic class overlap (different salts, SAME class e.g. Atorvastatin vs Rosuvastatin)
        shared_classes = new_classes & existing_classes
        if shared_classes:
            cls_label = ", ".join(cl.title() for cl in sorted(shared_classes))
            c = _save_conflict(
                db,
                patient_id=patient_id,
                conflict_type="class_overlap",
                severity="medium",
                title=f"Same Class Overlap: {cls_label} ({existing.brand_name} & {new_med.brand_name})",
                explanation=(
                    f"'{existing.brand_name}' ({existing.generic_salt}) and '{new_med.brand_name}' "
                    f"({new_med.generic_salt}) are different medicines in the same therapeutic class "
                    f"({cls_label}). Taking two from the same class usually needs doctor confirmation."
                ),
                doctor_question=(
                    f"I have both {existing.brand_name} and {new_med.brand_name} ({cls_label}). "
                    f"Was {new_med.brand_name} meant to replace {existing.brand_name}?"
                ),
                doc_a_id=existing.source_document_id,
                doc_b_id=new_med.source_document_id,
            )
            if c:
                created.append(c)

    return created


def detect_missing_chronic_meds(db: Session, new_doc_id: int) -> list[Conflict]:
    """
    Rule 5: Checks whether a newer prescription in a given therapeutic area
    (e.g., Diabetes or Cardiac) silently omits an older active chronic medicine
    from that same therapeutic area.
    """
    new_doc = db.query(Document).filter(Document.id == new_doc_id).first()
    if not new_doc or new_doc.doc_type not in ("prescription", "discharge"):
        return []

    new_doc_meds = (
        db.query(ActiveMedication)
        .filter(ActiveMedication.source_document_id == new_doc_id, ActiveMedication.is_active == True)  # noqa: E712
        .all()
    )
    if not new_doc_meds:
        return []

    new_salts: set[str] = set()
    new_areas: set[str] = set()
    for m in new_doc_meds:
        n = normalize_drug_name(db, m.brand_name)
        new_salts.update(n.salt_components)
        if n.therapeutic_area:
            new_areas.add(n.therapeutic_area)

    if not new_areas:
        return []

    older_meds = (
        db.query(ActiveMedication)
        .join(Document, ActiveMedication.source_document_id == Document.id)
        .filter(
            ActiveMedication.patient_id == new_doc.patient_id,
            ActiveMedication.source_document_id != new_doc_id,
            ActiveMedication.is_active == True,  # noqa: E712
            ActiveMedication.is_chronic == True,  # noqa: E712
            Document.doc_date < new_doc.doc_date,
        )
        .all()
    )

    created: list[Conflict] = []
    for old_med in older_meds:
        n_old = normalize_drug_name(db, old_med.brand_name)
        if n_old.is_unknown_salt or n_old.therapeutic_area not in new_areas:
            continue
        # Only flag if NONE of the old medicine's salts appear on the newer prescription
        if set(n_old.salt_components) & new_salts:
            continue

        salt_label = old_med.generic_salt or old_med.brand_name
        c = _save_conflict(
            db,
            patient_id=new_doc.patient_id,
            conflict_type="missing_chronic",
            severity="medium",
            title=f"Missing Chronic Med: {old_med.brand_name} ({salt_label})",
            explanation=(
                f"Your earlier {n_old.therapeutic_area} prescription included '{old_med.brand_name}' "
                f"({salt_label}), which does not appear on '{new_doc.title}' ({new_doc.doc_date}). "
                f"Do not stop it without confirming with your doctor."
            ),
            doctor_question=(
                f"My new prescription ({new_doc.title}) does not list {old_med.brand_name}. "
                f"Should I stop taking it or continue it?"
            ),
            doc_a_id=old_med.source_document_id,
            doc_b_id=new_doc_id,
        )
        if c:
            created.append(c)

    return created
