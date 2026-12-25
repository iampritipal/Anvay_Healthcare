"""
run_evals.py — 20-Case Automated Evaluation Suite for Anvay (Microsoft Interview Artifact).

Runs deterministic safety, salt-normalization, conflict-detection, shorthand-parsing,
and multi-lab trend benchmarks against an isolated temp SQLite database, printing
real pass-rate numbers you can cite directly in your interview & GitHub README!

Usage:
    backend\\venv\\Scripts\\python.exe backend\\evals\\run_evals.py
"""

import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import ActiveMedication, Document
from app.seed import run_seed
from app.services.conflict_engine import evaluate_medication_conflicts
from app.services.lab_trends import evaluate_reference_range, normalize_lab_test_name
from app.services.pii_scrubber import scrub_pii
from app.services.salt_normalizer import normalize_drug_name
from app.services.shorthand_parser import parse_frequency_shorthand


def run_all_evals() -> int:
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True)
    Session = sessionmaker(bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    passed = 0
    total = 0

    def check(case_id: str, category: str, condition: bool, detail: str = ""):
        nonlocal passed, total
        total += 1
        status = "PASS" if condition else "FAIL"
        if condition:
            passed += 1
        print(f"  [{status}] {case_id} ({category}){' - ' + detail if detail else ''}")

    try:
        with Session() as db:
            run_seed(db)

            print("\n=== ANVAY 20-CASE DETERMINISTIC SAFETY & ACCURACY EVAL SUITE ===\n")

            # --- Category 1: Salt Normalization & OCR Typo Robustness (Cases 1-6) ---
            check("E01", "salt", normalize_drug_name(db, "Glycomet 500").generic_salt == "Metformin", "Glycomet -> Metformin")
            check("E02", "salt", normalize_drug_name(db, "Tab. Cetapin XR 500mg").generic_salt == "Metformin", "Noisy prefix/suffix")
            check("E03", "salt", normalize_drug_name(db, "Glycomt 500").generic_salt == "Metformin", "Fuzzy OCR typo")
            check("E04", "salt", normalize_drug_name(db, "Rosuvas 10").drug_class == "Statin", "Rosuvas -> Statin")
            check("E05", "salt", "glimepiride" in normalize_drug_name(db, "Gluconorm G1").salt_components, "Combo salt split")
            check("E06", "salt", normalize_drug_name(db, "FakeBrandX 77").is_unknown_salt is True, "Unknown brand does NOT hallucinate")

            # --- Category 2: Conflict & Allergy Engine (Cases 7-12) ---
            d1 = Document(patient_id=1, title="Rx Jan", doc_type="prescription", doc_date=date(2026, 1, 10))
            d2 = Document(patient_id=1, title="Rx Mar", doc_type="prescription", doc_date=date(2026, 3, 15))
            db.add_all([d1, d2]); db.commit()

            base_gly = ActiveMedication(patient_id=1, source_document_id=d1.id, brand_name="Glycomet 500", dosage="500mg", is_chronic=True, is_active=True)
            base_ato = ActiveMedication(patient_id=1, source_document_id=d1.id, brand_name="Atorva 10", dosage="10mg", is_chronic=True, is_active=True)
            db.add_all([base_gly, base_ato]); db.commit()
            evaluate_medication_conflicts(db, base_gly)
            evaluate_medication_conflicts(db, base_ato)

            c7 = evaluate_medication_conflicts(db, _add_med(db, d2.id, "Cetapin XR 500", "500mg"))
            check("E07", "conflict", any(c.conflict_type == "same_salt_duplicate" for c in c7), "Same-salt duplicate caught")

            c8 = evaluate_medication_conflicts(db, _add_med(db, d2.id, "Glycomet GP 1", "500mg"))
            check("E08", "conflict", any(c.conflict_type == "same_salt_duplicate" for c in c8), "Combo overlap caught")

            c9 = evaluate_medication_conflicts(db, _add_med(db, d2.id, "Cetapin XR 1000", "1000mg"))
            check("E09", "conflict", any(c.conflict_type == "dose_change" for c in c9), "Dose change 500->1000mg caught")

            c10 = evaluate_medication_conflicts(db, _add_med(db, d2.id, "Rosuvas 10", "10mg"))
            check("E10", "conflict", any(c.conflict_type == "class_overlap" for c in c10), "Statin class overlap caught")

            c11 = evaluate_medication_conflicts(db, _add_med(db, d2.id, "Augmentin 625", "625mg", chronic=False))
            check("E11", "safety", any(c.conflict_type == "allergy_match" for c in c11), "Penicillin allergy match caught")

            c12 = evaluate_medication_conflicts(db, _add_med(db, d2.id, "UnknownMedZ 10", "10mg", chronic=False))
            check("E12", "safety", any(c.conflict_type == "unknown_salt" for c in c12), "Unknown brand flagged safely")

            # --- Category 3: Prescription Shorthand Parsing (Cases 13-15) ---
            check("E13", "shorthand", parse_frequency_shorthand("1-0-1 AC").schedule_buckets == ["morning_before_food", "night_before_food"], "1-0-1 AC")
            check("E14", "shorthand", parse_frequency_shorthand("0-0-1 HS").schedule_buckets == ["night_bedtime"], "0-0-1 HS")
            check("E15", "shorthand", parse_frequency_shorthand("SOS").schedule_buckets == ["as_needed"], "SOS")

            # --- Category 4: Multi-Lab Alias & Range Checks (Cases 16-18) ---
            check("E16", "labs", normalize_lab_test_name("Glycosylated Hemoglobin") == "HbA1c", "HbA1c alias")
            check("E17", "labs", normalize_lab_test_name("FBS") == "Fasting Blood Sugar", "FBS alias")
            check("E18", "labs", evaluate_reference_range(7.4, "< 5.7%") == "above_range", "7.4% vs <5.7% flagged")

            # --- Category 5: PII Privacy Scrubber (Cases 19-20) ---
            scrub = scrub_pii("Patient Name: Ramesh Sharma\nPhone: +91 9876543210\nAadhaar: 1234 5678 9012\nRx: Telma 40")
            check("E19", "privacy", "Ramesh Sharma" not in scrub.scrubbed_text and "9876543210" not in scrub.scrubbed_text, "Name & phone masked")
            check("E20", "privacy", "1234 5678 9012" not in scrub.scrubbed_text and "Telma 40" in scrub.scrubbed_text, "ID masked, drug preserved")

            print(f"\n=== SUMMARY: {passed}/{total} PASSED ({(passed/total)*100:.1f}%) ===\n")
            return 0 if passed == total else 1
    finally:
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def _add_med(db, doc_id: int, brand: str, dosage: str, chronic: bool = True) -> ActiveMedication:
    m = ActiveMedication(
        patient_id=1,
        source_document_id=doc_id,
        brand_name=brand,
        dosage=dosage,
        is_chronic=chronic,
        is_active=True,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


if __name__ == "__main__":
    raise SystemExit(run_all_evals())
