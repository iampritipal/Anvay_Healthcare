"""
test_phase1.py — Isolated pytest suite for Anvay Phase 1 Foundation.

Uses a temporary SQLite database per test run so `backend/data/anvay.db`
is NEVER polluted with dummy test users!

Tests:
1. Health check & seeded drug-salt catalog (>= 100 entries)
2. Auth login, invalid password rejection, and invalid email rejection
3. Missing/invalid JWT returns 401 Unauthorized
4. Patient safety profile read + PUT round-trip update
5. RBAC security rules (caregiver permissions + stranger isolation)
6. Drug-salt catalog search finds Metformin for both Glycomet and Cetapin
"""

import os
import sys
import tempfile
import uuid

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Ensure `backend/` is on sys.path so `app` imports cleanly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.database import Base, get_db
from app.main import app
from app.seed import run_seed


@pytest.fixture()
def client():
    """Creates a fresh temporary SQLite DB seeded with demo data for each test."""
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_url = f"sqlite:///{db_path}"

    test_engine = create_engine(test_url, connect_args={"check_same_thread": False}, future=True)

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
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_health_and_seeded_catalog(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["drug_catalog_count"] >= 100


def test_auth_login_bad_password_and_invalid_email(client: TestClient):
    token = _login(client, "ramesh@anvay.demo", "AnvayDemo123!")
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "patient"

    bad = client.post("/auth/login", json={"email": "ramesh@anvay.demo", "password": "wrong"})
    assert bad.status_code == 401

    invalid_email = client.post(
        "/auth/register",
        json={
            "name": "Bad Email",
            "email": "not-an-email",
            "password": "Password123!",
            "role": "patient",
        },
    )
    assert invalid_email.status_code == 422


def test_missing_token_returns_401(client: TestClient):
    assert client.get("/profile").status_code == 401
    assert client.get("/auth/me").status_code == 401


def test_profile_update_round_trip(client: TestClient):
    ramesh_token = _login(client, "ramesh@anvay.demo", "AnvayDemo123!")
    headers = {"Authorization": f"Bearer {ramesh_token}"}

    updated = client.put(
        "/profile",
        headers=headers,
        json={
            "age": 63,
            "chronic_conditions": ["Type 2 Diabetes", "Hypertension", "Dyslipidemia"],
            "allergies": ["Penicillin", "Sulfa"],
            "emergency_contact_name": "Priya Sharma (Daughter)",
            "emergency_contact_phone": "+91-98000-00002",
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["age"] == 63
    assert "Sulfa" in body["allergies"]
    assert "Dyslipidemia" in body["chronic_conditions"]
    assert body["emergency_contact_phone"] == "+91-98000-00002"

    fetched = client.get("/profile", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["allergies"] == ["Penicillin", "Sulfa"]


def test_rbac_enforcement(client: TestClient):
    ramesh_token = _login(client, "ramesh@anvay.demo", "AnvayDemo123!")
    priya_token = _login(client, "priya@anvay.demo", "AnvayDemo123!")

    ramesh_id = client.get("/auth/me", headers={"Authorization": f"Bearer {ramesh_token}"}).json()["id"]

    # Caregiver Priya CAN read Ramesh's safety profile
    cg_prof = client.get(
        f"/profile?patient_id={ramesh_id}",
        headers={"Authorization": f"Bearer {priya_token}"},
    )
    assert cg_prof.status_code == 200
    assert "Penicillin" in cg_prof.json()["allergies"]

    # Caregiver Priya CANNOT modify RBAC permissions (403 Forbidden!)
    cg_escalate = client.put(
        "/caregiver/permissions",
        headers={"Authorization": f"Bearer {priya_token}"},
        json={
            "caregiver_email": "priya@anvay.demo",
            "can_view_private_docs": True,
        },
    )
    assert cg_escalate.status_code == 403

    # By default, Priya does NOT have access to private documents
    perms = client.get(
        "/caregiver/permissions",
        headers={"Authorization": f"Bearer {priya_token}"},
    ).json()
    assert len(perms) == 1
    assert perms[0]["can_view_private_docs"] is False

    # An unrelated new patient CANNOT access Ramesh's profile (403 Forbidden!)
    stranger_email = f"stranger_{uuid.uuid4().hex[:6]}@anvay.demo"
    reg = client.post(
        "/auth/register",
        json={
            "name": "Stranger User",
            "email": stranger_email,
            "password": "Password123!",
            "role": "patient",
            "preferred_lang": "en",
        },
    )
    assert reg.status_code == 201
    stranger_token = reg.json()["access_token"]
    blocked = client.get(
        f"/profile?patient_id={ramesh_id}",
        headers={"Authorization": f"Bearer {stranger_token}"},
    )
    assert blocked.status_code == 403


def test_drug_salt_catalog_search(client: TestClient):
    gly = client.get("/catalog/search?q=glycomet").json()
    cet = client.get("/catalog/search?q=cetapin").json()
    assert any("Metformin" in row["generic_salt"] for row in gly)
    assert any("Metformin" in row["generic_salt"] for row in cet)
