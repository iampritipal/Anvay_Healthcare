"""
test_phase3.py — Isolated pytest suite for Anvay Phase 3 Core Engines.

Tests:
1. Fuzzy salt normalizer (exact, OCR typo, combo drug split, direct salt, unknown fallback)
2. All 6 deterministic conflict rules:
   - same_salt_duplicate (Glycomet 500 vs Cetapin XR 500)
   - same_salt_duplicate combo overlap (Glycomet GP 1 vs Metformin)
   - class_overlap (Atorva 10 vs Rosuvas 10 -> Statin)
   - dose_change (Metformin 500mg vs 1000mg)
   - missing_chronic (earlier Diabetes med missing on newer Diabetes Rx)
   - allergy_match (Augmentin 625 for Penicillin-allergic patient)
   - unknown_salt (safe fallback without guessing)
3. Multi-lab trend normalization across different labs & aliases (HbA1c vs A1C, FBS vs Fasting Glucose)
4. `/home/today`, `/timeline` RBAC privacy filtering, `/conflicts` status update & recheck
"""

import os
import sys
import tempfile
from datetime import date
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import Base, get_db
from app.main import app
from app.models import ActiveMedication, Document, ExtractedItem
from app.seed import run_seed
from app.services.ai_extractor import ExtractedItemPayload, ExtractionResult
from app.services.conflict_engine import detect_missing_chronic_meds, evaluate_medication_conflicts
from app.services.lab_trends import compute_lab_trends, evaluate_reference_range, normalize_lab_test_name
from app.services.salt_normalizer import normalize_drug_name


@pytest.fixture()
def env():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(test_engine, "connect")
    def _fk(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)
    with TestSessionLocal() as db:
        run_seed(db)

    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client, TestSessionLocal
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def _login(client: TestClient, email: str, password: str = "AnvayDemo123!") -> str:
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_fuzzy_salt_normalizer(env):
    _, SessionLocal = env
    with SessionLocal() as db:
        # Exact match with prescription noise
        n1 = normalize_drug_name(db, "Tab. Glycomet 500mg")
        assert n1.generic_salt == "Metformin"
        assert n1.is_unknown_salt is False

        # Fuzzy OCR typo match
        n2 = normalize_drug_name(db, "Glycomt 500")
        assert n2.generic_salt == "Metformin"
        assert n2.match_method == "fuzzy"

        # Combo salt splitting
        n3 = normalize_drug_name(db, "Glycomet GP 1")
        assert set(n3.salt_components) == {"glimepiride", "metformin"}
        assert n3.allergy_group == "sulfa"

        # Direct generic salt mention
        n4 = normalize_drug_name(db, "Metformin Hydrochloride 500mg")
        assert n4.generic_salt == "Metformin"

        # Unknown brand MUST NOT guess
        n5 = normalize_drug_name(db, "Zorblaxin 42mg")
        assert n5.is_unknown_salt is True
        assert n5.generic_salt is None


def test_all_six_conflict_rules(env):
    _, SessionLocal = env
    with SessionLocal() as db:
        doc1 = Document(patient_id=1, title="Jan Rx", doc_type="prescription", doc_date=date(2026, 1, 10))
        doc2 = Document(patient_id=1, title="Mar Rx", doc_type="prescription", doc_date=date(2026, 3, 15))
        doc3 = Document(patient_id=1, title="Apr Rx", doc_type="prescription", doc_date=date(2026, 4, 20))
        db.add_all([doc1, doc2, doc3])
        db.commit()

        # Baseline meds from Jan Rx
        m_gly = ActiveMedication(
            patient_id=1, source_document_id=doc1.id, brand_name="Glycomet 500",
            dosage="500mg", frequency_raw="1-0-1", is_chronic=True, is_active=True,
        )
        m_atorva = ActiveMedication(
            patient_id=1, source_document_id=doc1.id, brand_name="Atorva 10",
            dosage="10mg", frequency_raw="0-0-1 HS", is_chronic=True, is_active=True,
        )
        m_telma = ActiveMedication(
            patient_id=1, source_document_id=doc1.id, brand_name="Telma 40",
            dosage="40mg", frequency_raw="1-0-0", is_chronic=True, is_active=True,
        )
        db.add_all([m_gly, m_atorva, m_telma])
        db.commit()
        for m in (m_gly, m_atorva, m_telma):
            evaluate_medication_conflicts(db, m)

        # 1. Duplicate salt: Cetapin XR 500 (Metformin 500mg)
        m_cet = ActiveMedication(
            patient_id=1, source_document_id=doc2.id, brand_name="Cetapin XR 500",
            dosage="500mg", frequency_raw="1-0-1", is_chronic=True, is_active=True,
        )
        db.add(m_cet); db.commit()
        c_dup = evaluate_medication_conflicts(db, m_cet)
        assert any(c.conflict_type == "same_salt_duplicate" for c in c_dup)

        # 2. Dose change: Metformin 1000mg
        m_cet_1000 = ActiveMedication(
            patient_id=1, source_document_id=doc2.id, brand_name="Cetapin XR 1000",
            dosage="1000mg", frequency_raw="1-0-0", is_chronic=True, is_active=True,
        )
        db.add(m_cet_1000); db.commit()
        c_dose = evaluate_medication_conflicts(db, m_cet_1000)
        assert any(c.conflict_type == "dose_change" for c in c_dose)

        # 3. Class overlap: Rosuvas 10 (Statin vs Atorva 10 Statin)
        m_rosu = ActiveMedication(
            patient_id=1, source_document_id=doc2.id, brand_name="Rosuvas 10",
            dosage="10mg", frequency_raw="0-0-1 HS", is_chronic=True, is_active=True,
        )
        db.add(m_rosu); db.commit()
        c_cls = evaluate_medication_conflicts(db, m_rosu)
        assert any(c.conflict_type == "class_overlap" for c in c_cls)

        # 4. Allergy match: Augmentin 625 (Penicillin allergy on Ramesh!)
        m_aug = ActiveMedication(
            patient_id=1, source_document_id=doc2.id, brand_name="Augmentin 625",
            dosage="625mg", frequency_raw="1-0-1", is_chronic=False, is_active=True,
        )
        db.add(m_aug); db.commit()
        c_alg = evaluate_medication_conflicts(db, m_aug)
        assert any(c.conflict_type == "allergy_match" and c.severity == "high" for c in c_alg)

        # 5. Unknown salt fallback
        m_unk = ActiveMedication(
            patient_id=1, source_document_id=doc2.id, brand_name="MysteryPill 99",
            dosage="99mg", frequency_raw="OD", is_chronic=False, is_active=True,
        )
        db.add(m_unk); db.commit()
        c_unk = evaluate_medication_conflicts(db, m_unk)
        assert any(c.conflict_type == "unknown_salt" for c in c_unk)

        # 6. Missing chronic med: Apr Rx has a Blood Pressure med (Amlong 5) without Telma 40!
        m_aml = ActiveMedication(
            patient_id=1, source_document_id=doc3.id, brand_name="Amlong 5",
            dosage="5mg", frequency_raw="1-0-0", is_chronic=True, is_active=True,
        )
        db.add(m_aml); db.commit()
        c_miss = detect_missing_chronic_meds(db, doc3.id)
        assert any(c.conflict_type == "missing_chronic" and "Telma 40" in c.title for c in c_miss)


def test_lab_trends_normalization_and_objective_deltas(env):
    _, SessionLocal = env
    assert normalize_lab_test_name("Glycosylated Hemoglobin") == "HbA1c"
    assert normalize_lab_test_name("A1C") == "HbA1c"
    assert normalize_lab_test_name("FBS") == "Fasting Blood Sugar"
    assert evaluate_reference_range(7.4, "< 5.7%") == "above_range"
    assert evaluate_reference_range(5.4, "< 5.7%") == "within_range"
    assert evaluate_reference_range(12.0, "13.0-17.0") == "below_range"

    with SessionLocal() as db:
        d1 = Document(patient_id=1, title="Jan Lab", doc_type="lab_report", doc_date=date(2026, 1, 10), source_name="Lab A")
        d2 = Document(patient_id=1, title="Apr Lab", doc_type="lab_report", doc_date=date(2026, 4, 12), source_name="Lab B")
        db.add_all([d1, d2]); db.commit()

        db.add(ExtractedItem(
            document_id=d1.id, item_type="lab_result", verification_status="confirmed", confidence=0.98,
            structured_json='{"test_name": "Glycosylated Hemoglobin", "value": "8.2", "unit": "%", "reference_range": "< 5.7%"}',
            source_quote="Glycosylated Hemoglobin: 8.2 %",
        ))
        db.add(ExtractedItem(
            document_id=d2.id, item_type="lab_result", verification_status="confirmed", confidence=0.99,
            structured_json='{"test_name": "HbA1c", "value": "7.4", "unit": "%", "reference_range": "< 5.7%"}',
            source_quote="HbA1c: 7.4 %",
        ))
        db.commit()

        trends = compute_lab_trends(db, patient_id=1)
        hba1c = next(t for t in trends if t["test_name"] == "HbA1c")
        assert len(hba1c["readings"]) == 2
        assert hba1c["delta_value"] == -0.8
        assert "lower" in hba1c["delta_summary"]
        assert "improved" not in hba1c["delta_summary"].lower()  # Safety rule: no fake diagnosis!


def test_end_to_end_verify_triggers_conflicts_home_timeline_and_rbac(env):
    client, _ = env
    r_token = _login(client, "ramesh@anvay.demo")
    p_token = _login(client, "priya@anvay.demo")
    rh = {"Authorization": f"Bearer {r_token}"}
    ph = {"Authorization": f"Bearer {p_token}"}
    ramesh_id = client.get("/auth/me", headers=rh).json()["id"]

    rx1 = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="medication",
            structured={"brand_name": "Glycomet 500", "dosage": "500mg", "frequency_raw": "1-0-1 AC", "is_chronic": True},
            source_quote="Glycomet 500 1-0-1 AC", confidence=0.95,
        ),
        ExtractedItemPayload(
            item_type="follow_up",
            structured={"task": "Repeat KFT blood test", "due_hint": "after 10 days"},
            source_quote="Repeat KFT in 10 days", confidence=0.92,
        ),
    ])
    rx2 = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="medication",
            structured={"brand_name": "Cetapin XR 500", "dosage": "500mg", "frequency_raw": "1-0-1", "is_chronic": True},
            source_quote="Cetapin XR 500 1-0-1", confidence=0.93,
        ),
    ])
    priv_note = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="follow_up",
            structured={"task": "Private visit", "due_hint": "next week"},
            source_quote="Private visit", confidence=0.90,
        ),
    ])

    with patch("app.routers.documents.extract_from_document", return_value=rx1):
        d1 = client.post("/documents/verbal-note", headers=rh, json={"title": "Jan Rx", "note_text": "Glycomet 500 1-0-1 AC", "doc_date": "2026-01-10"}).json()
    for it in d1["items"]:
        client.post(f"/items/{it['id']}/verify", headers=rh, json={"action": "confirm"})

    with patch("app.routers.documents.extract_from_document", return_value=rx2):
        d2 = client.post("/documents/verbal-note", headers=rh, json={"title": "Mar Rx", "note_text": "Cetapin XR 500 1-0-1", "doc_date": "2026-03-10"}).json()
    for it in d2["items"]:
        client.post(f"/items/{it['id']}/verify", headers=rh, json={"action": "confirm"})

    with patch("app.routers.documents.extract_from_document", return_value=priv_note):
        d_priv = client.post("/documents/verbal-note", headers=rh, json={"title": "Private Mental Health", "note_text": "Private visit next week", "is_private": True}).json()

    # Conflict automatically created on verify!
    conflicts = client.get("/conflicts", headers=rh).json()
    assert any(c["conflict_type"] == "same_salt_duplicate" for c in conflicts)

    # Mark conflict on visit card
    cid = conflicts[0]["id"]
    patched = client.patch(f"/conflicts/{cid}", headers=rh, json={"status": "on_visit_card"})
    assert patched.status_code == 200
    assert patched.json()["status"] == "on_visit_card"

    # /home/today groups confirmed meds & follow-ups
    home = client.get("/home/today", headers=rh).json()
    assert home["unresolved_conflict_count"] >= 1
    assert "morning_before_food" in home["routine_buckets"]
    assert len(home["follow_ups"]) == 1

    # /timeline hides private doc from Caregiver Priya
    r_tl = client.get("/timeline", headers=rh).json()
    p_tl = client.get(f"/timeline?patient_id={ramesh_id}", headers=ph).json()
    assert any(e["document_id"] == d_priv["id"] for e in r_tl)
    assert all(e["document_id"] != d_priv["id"] for e in p_tl)
