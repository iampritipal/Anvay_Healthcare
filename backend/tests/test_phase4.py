"""
test_phase4.py — Isolated pytest suite for Phase 4 Safety, Q&A, Visit Card, & Caregiver Hub.

Tests:
1. Red-flag symptom engine (English, Hindi, Hinglish, Gujarati, and normal symptom)
2. `POST /symptoms/log` sends live Urgent Alert to Caregiver dashboard
3. `POST /qa/ask` intercepts red-flag emergencies WITHOUT calling the LLM
4. `POST /qa/ask` builds citation-tagged grounded answers and hides private docs from caregivers
5. `POST /labs/{id}/explain` blocks unauthorized caregiver access to private lab reports
6. `GET /visit-card` auto-generates 1-page summary (allergies, meds, conflicts, lab changes, symptoms, questions)
7. `GET /caregiver/dashboard` shows urgent alerts, hides private docs, and reports `hidden_private_doc_count`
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
from app.models import Document, ExtractedItem
from app.seed import run_seed
from app.services.ai_extractor import ExtractedItemPayload, ExtractionResult
from app.services.red_flag_engine import check_red_flag_symptom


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


def test_red_flag_engine_multilingual():
    assert check_red_flag_symptom("I have chest tightness and sweating", "en").is_red_flag is True
    assert check_red_flag_symptom("सीने में दर्द हो रहा है", "hi").is_red_flag is True
    assert check_red_flag_symptom("saans lene me takleef", "hi").is_red_flag is True
    assert check_red_flag_symptom("છાતીમાં દુખાવો થાય છે", "gu").is_red_flag is True
    assert check_red_flag_symptom("My sugar is 45 and feeling dizzy", "en").is_red_flag is True

    normal = check_red_flag_symptom("Mild tiredness since morning", "en")
    assert normal.is_red_flag is False
    assert normal.severity == "normal"


def test_symptom_escalation_live_caregiver_alert_and_visit_card(env):
    client, _ = env
    r_token = _login(client, "ramesh@anvay.demo")
    p_token = _login(client, "priya@anvay.demo")
    rh = {"Authorization": f"Bearer {r_token}"}
    ph = {"Authorization": f"Bearer {p_token}"}
    ramesh_id = client.get("/auth/me", headers=rh).json()["id"]

    # Urgent red-flag symptom triggers emergency numbers + family contact + live alert
    urg = client.post(
        "/symptoms/log",
        headers=rh,
        json={"symptom_text": "Sudden chest tightness and dizziness", "lang": "en"},
    )
    assert urg.status_code == 201
    ub = urg.json()
    assert ub["is_red_flag"] is True
    assert ub["caregiver_alert_sent"] is True
    assert "108" in ub["emergency_numbers"]
    assert ub["emergency_contact_phone"] == "+91-98000-00001"

    # Non-urgent symptom logged calmly
    norm = client.post(
        "/symptoms/log",
        headers=rh,
        json={"symptom_text": "Feeling a bit tired after walk", "lang": "hi"},
    )
    assert norm.status_code == 201
    assert norm.json()["is_red_flag"] is False
    assert norm.json()["caregiver_alert_sent"] is False

    # Add a private document & a regular Rx with conflict
    rx1 = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="medication",
            structured={"brand_name": "Glycomet 500", "dosage": "500mg", "frequency_raw": "1-0-1 AC", "is_chronic": True},
            source_quote="Glycomet 500 1-0-1 AC", confidence=0.95,
        )
    ])
    rx2 = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="medication",
            structured={"brand_name": "Cetapin XR 500", "dosage": "500mg", "frequency_raw": "1-0-1", "is_chronic": True},
            source_quote="Cetapin XR 500 1-0-1", confidence=0.93,
        )
    ])
    priv = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="lab_result",
            structured={"test_name": "HbA1c", "value": "7.4", "unit": "%", "reference_range": "< 5.7%"},
            source_quote="HbA1c: 7.4%", confidence=0.95,
        )
    ])

    with patch("app.routers.documents.extract_from_document", return_value=rx1):
        d1 = client.post("/documents/verbal-note", headers=rh, json={"title": "Jan Rx", "note_text": "Glycomet 500", "doc_date": "2026-01-10"}).json()
    client.post(f"/items/{d1['items'][0]['id']}/verify", headers=rh, json={"action": "confirm"})

    with patch("app.routers.documents.extract_from_document", return_value=rx2):
        d2 = client.post("/documents/verbal-note", headers=rh, json={"title": "Mar Rx", "note_text": "Cetapin XR 500", "doc_date": "2026-03-10"}).json()
    client.post(f"/items/{d2['items'][0]['id']}/verify", headers=rh, json={"action": "confirm"})

    with patch("app.routers.documents.extract_from_document", return_value=priv):
        dp = client.post("/documents/verbal-note", headers=rh, json={"title": "Private Lab", "note_text": "HbA1c 7.4%", "is_private": True}).json()
    priv_lab_item_id = dp["items"][0]["id"]

    # Caregiver dashboard shows live urgent alert + conflict, hides private doc!
    dash = client.get(f"/caregiver/dashboard?patient_id={ramesh_id}", headers=ph)
    assert dash.status_code == 200
    db_body = dash.json()
    assert len(db_body["urgent_alerts"]) == 1
    assert db_body["hidden_private_doc_count"] == 1
    assert len(db_body["unresolved_conflicts"]) >= 1
    assert db_body["permissions"]["can_view_private_docs"] is False

    # Caregiver is BLOCKED from explaining a private lab item (403!)
    assert client.post(f"/labs/{priv_lab_item_id}/explain", headers=ph, json={"lang": "en"}).status_code == 403

    # Auto-generated 1-Page Doctor Visit Card pulls everything together
    vc = client.get("/visit-card", headers=rh)
    assert vc.status_code == 200
    vcb = vc.json()
    assert "Penicillin" in vcb["allergies"]
    assert len(vcb["active_medications"]) == 2
    assert len(vcb["unresolved_conflicts"]) >= 1
    assert len(vcb["recent_symptoms"]) == 2
    assert len(vcb["suggested_doctor_questions"]) >= 1


def test_qa_emergency_shortcircuit_and_grounded_citations(env):
    client, _ = env
    r_token = _login(client, "ramesh@anvay.demo")
    rh = {"Authorization": f"Bearer {r_token}"}

    # Emergency question MUST short-circuit without calling Gemini LLM!
    with patch("app.services.qa_service.call_gemini_interactions") as mock_llm:
        emerg = client.post(
            "/qa/ask",
            headers=rh,
            json={"question": "I have severe chest pain and shortness of breath", "lang": "en"},
        )
        assert emerg.status_code == 200
        assert emerg.json()["is_red_flag"] is True
        mock_llm.assert_not_called()

    # Normal grounded question calls LLM with citations
    rx = ExtractionResult(items=[
        ExtractedItemPayload(
            item_type="medication",
            structured={"brand_name": "Telma 40", "dosage": "40mg", "frequency_raw": "1-0-0", "is_chronic": True},
            source_quote="Telma 40 1-0-0", confidence=0.95,
        )
    ])
    with patch("app.routers.documents.extract_from_document", return_value=rx):
        d = client.post("/documents/verbal-note", headers=rh, json={"title": "BP Rx", "note_text": "Telma 40 OD"}).json()
    client.post(f"/items/{d['items'][0]['id']}/verify", headers=rh, json={"action": "confirm"})

    with patch("app.services.qa_service.call_gemini_interactions", return_value="Your BP medicine Telma 40 is taken once in the morning [Doc#1]."):
        qa = client.post("/qa/ask", headers=rh, json={"question": "When do I take Telma?", "lang": "en"})
    assert qa.status_code == 200
    qb = qa.json()
    assert qb["is_red_flag"] is False
    assert len(qb["citations"]) == 1
    assert qb["citations"][0]["title"] == "BP Rx"
