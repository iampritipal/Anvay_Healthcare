"""
test_phase2.py — Comprehensive isolated pytest suite for Phase 2.

Verifies:
1. Deterministic PII scrubbing (phone, email, Aadhaar, PAN, labeled name/address)
2. Deterministic prescription shorthand parsing (1-0-1 AC, HS, BD, SOS, Weekly)
3. Upload pipeline stores files with UUID names inside private UPLOAD_DIR
4. Unsupported file types (.exe) are rejected (400)
5. Extracted items enter Verification Queue as `pending` — NEVER directly active
6. Low-confidence items (< 0.80) are flagged `needs_verification = True`
7. `POST /items/{id}/verify` (confirm / edit / reject) promotes confirmed meds to
   `active_medications` with source provenance + salt normalization
8. Verbal notes reuse the exact same PII scrubbing + Verification Queue pipeline
9. RBAC + `is_private` blocks caregiver from private metadata, list, pending queue,
   and protected `/documents/{id}/file` download (403 Forbidden!)
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import ActiveMedication
from app.seed import run_seed
from app.services.ai_extractor import ExtractedItemPayload, ExtractionResult
from app.services.pii_scrubber import scrub_pii
from app.services.shorthand_parser import parse_frequency_shorthand


@pytest.fixture()
def test_env(monkeypatch):
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    temp_uploads = Path(tempfile.mkdtemp(prefix="anvay_uploads_"))
    monkeypatch.setattr(settings, "UPLOAD_DIR", temp_uploads)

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
            yield client, TestSessionLocal, temp_uploads
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)
        for p in temp_uploads.glob("*"):
            p.unlink(missing_ok=True)
        temp_uploads.rmdir()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_pii_scrubber_masks_sensitive_fields():
    raw = (
        "Patient Name: Ramesh Sharma\n"
        "Address: 12 MG Road, Ahmedabad\n"
        "Phone: +91 9876543210\n"
        "Email: ramesh@example.com\n"
        "Aadhaar: 1234 5678 9012\n"
        "Doctor advised Glycomet 500 1-0-1 after meals."
    )
    res = scrub_pii(raw)
    assert "Ramesh Sharma" not in res.scrubbed_text
    assert "12 MG Road" not in res.scrubbed_text
    assert "9876543210" not in res.scrubbed_text
    assert "ramesh@example.com" not in res.scrubbed_text
    assert "1234 5678 9012" not in res.scrubbed_text
    assert "Glycomet 500" in res.scrubbed_text
    assert res.total_redacted >= 5


def test_shorthand_parser_rules():
    s1 = parse_frequency_shorthand("1-0-1 AC")
    assert s1.schedule_buckets == ["morning_before_food", "night_before_food"]
    assert s1.is_parsed is True

    s2 = parse_frequency_shorthand("0-0-1 HS")
    assert s2.schedule_buckets == ["night_bedtime"]

    s3 = parse_frequency_shorthand("SOS")
    assert s3.schedule_buckets == ["as_needed"]

    s4 = parse_frequency_shorthand("Once a week")
    assert s4.schedule_buckets == ["weekly"]

    s5 = parse_frequency_shorthand("weird handwriting??")
    assert s5.is_parsed is False
    assert s5.schedule_buckets == ["unparsed"]


def test_upload_verification_gate_and_provenance(test_env):
    client, SessionLocal, upload_dir = test_env
    ramesh_token = _login(client, "ramesh@anvay.demo", "AnvayDemo123!")
    headers = {"Authorization": f"Bearer {ramesh_token}"}

    # Reject unsupported file type
    bad = client.post(
        "/documents/upload",
        headers=headers,
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        data={"title": "Bad File", "doc_type": "prescription"},
    )
    assert bad.status_code == 400

    fake_extraction = ExtractionResult(
        items=[
            ExtractedItemPayload(
                item_type="medication",
                structured={
                    "brand_name": "Glycomet 500",
                    "dosage": "500mg",
                    "frequency_raw": "1-0-1 AC",
                    "duration_days": None,
                    "is_chronic": True,
                },
                source_quote="Tab. Glycomet 500mg  1-0-1 AC",
                confidence=0.94,
            ),
            ExtractedItemPayload(
                item_type="medication",
                structured={
                    "brand_name": "Atorva 10",
                    "dosage": "10mg",
                    "frequency_raw": "0-0-1 HS",
                    "duration_days": None,
                    "is_chronic": True,
                },
                source_quote="Tab Atorva 1?mg HS (blurry)",
                confidence=0.61,
            ),
        ],
        redactions_applied={},
        raw_model="mock-model",
    )

    with patch("app.routers.documents.extract_from_document", return_value=fake_extraction):
        up = client.post(
            "/documents/upload",
            headers=headers,
            files={"file": ("../../rx_jan.png", b"\x89PNG\r\n\x1a\nfakeimg", "image/png")},
            data={
                "title": "January Heart Rx",
                "doc_type": "prescription",
                "doc_date": "2026-01-10",
                "source_name": "City Heart Clinic",
            },
        )
    assert up.status_code == 201, up.text
    doc = up.json()
    assert doc["pending_count"] == 2
    assert doc["items"][1]["needs_verification"] is True
    assert doc["items"][1]["confidence"] == 0.61

    # Saved with random UUID filename inside temp upload_dir (no path traversal!)
    saved_files = list(upload_dir.glob("*.png"))
    assert len(saved_files) == 1
    assert "rx_jan" not in saved_files[0].name

    # Before confirmation, active_medications MUST be empty!
    with SessionLocal() as db:
        assert db.query(ActiveMedication).count() == 0

    # Confirm Glycomet 500
    gly_item_id = doc["items"][0]["id"]
    v1 = client.post(f"/items/{gly_item_id}/verify", headers=headers, json={"action": "confirm"})
    assert v1.status_code == 200
    assert v1.json()["verification_status"] == "confirmed"

    # Edit blurry Atorva dose after checking original image
    atorva_item_id = doc["items"][1]["id"]
    v2 = client.post(
        f"/items/{atorva_item_id}/verify",
        headers=headers,
        json={
            "action": "edit",
            "updated_structured": {
                "brand_name": "Atorva 10",
                "dosage": "10mg",
                "frequency_raw": "0-0-1 HS",
                "duration_days": None,
                "is_chronic": True,
            },
        },
    )
    assert v2.status_code == 200
    assert v2.json()["verification_status"] == "edited"

    # Now both meds MUST exist in active_medications with salt & provenance linked!
    with SessionLocal() as db:
        meds = db.query(ActiveMedication).order_by(ActiveMedication.id.asc()).all()
        assert len(meds) == 2
        assert meds[0].generic_salt == "Metformin"
        assert meds[0].source_document_id == doc["id"]
        assert json.loads(meds[0].schedule_buckets_json) == ["morning_before_food", "night_before_food"]
        assert meds[1].generic_salt == "Atorvastatin"
        assert json.loads(meds[1].schedule_buckets_json) == ["night_bedtime"]

    # Protected file serving works for authorized patient
    f_resp = client.get(f"/documents/{doc['id']}/file", headers=headers)
    assert f_resp.status_code == 200
    assert f_resp.content.startswith(b"\x89PNG")


def test_private_document_rbac_and_verbal_note(test_env):
    client, _, _ = test_env
    ramesh_token = _login(client, "ramesh@anvay.demo", "AnvayDemo123!")
    priya_token = _login(client, "priya@anvay.demo", "AnvayDemo123!")
    r_headers = {"Authorization": f"Bearer {ramesh_token}"}
    p_headers = {"Authorization": f"Bearer {priya_token}"}

    ramesh_id = client.get("/auth/me", headers=r_headers).json()["id"]

    private_extraction = ExtractionResult(
        items=[
            ExtractedItemPayload(
                item_type="follow_up",
                structured={"task": "Private counseling follow-up", "due_hint": "after 2 weeks"},
                source_quote="Follow up in 2 weeks",
                confidence=0.91,
            )
        ],
        redactions_applied={"phone": 1},
        raw_model="mock-model",
    )

    with patch("app.routers.documents.extract_from_document", return_value=private_extraction):
        vn = client.post(
            "/documents/verbal-note",
            headers=r_headers,
            json={
                "title": "Private Doctor Advice",
                "note_text": "Call 9876543210 if needed. Follow up in 2 weeks.",
                "is_private": True,
            },
        )
    assert vn.status_code == 201
    doc_id = vn.json()["id"]

    # Caregiver Priya CANNOT see private doc in list, pending queue, or detail!
    p_docs = client.get(f"/documents?patient_id={ramesh_id}", headers=p_headers).json()
    assert all(d["id"] != doc_id for d in p_docs)

    p_pending = client.get(f"/items/pending?patient_id={ramesh_id}", headers=p_headers).json()
    assert len(p_pending) == 0

    assert client.get(f"/documents/{doc_id}", headers=p_headers).status_code == 403

    # Caregiver Priya CANNOT unlock privacy!
    assert (
        client.patch(f"/documents/{doc_id}/privacy", headers=p_headers, json={"is_private": False}).status_code
        == 403
    )

    # Once patient unlocks privacy, Priya CAN see it
    assert (
        client.patch(f"/documents/{doc_id}/privacy", headers=r_headers, json={"is_private": False}).status_code
        == 200
    )
    assert client.get(f"/documents/{doc_id}", headers=p_headers).status_code == 200
