# Anvay (अन्वय) — Verified, Traceable Care Coordination Platform

> **Problem Statement:** Patients struggle after clinic visits with confusing medical jargon, scattered reports across doctors, conflicting prescriptions, missed follow-ups, language barriers, and uncoordinated family care. Existing apps only store PDFs or give stateless AI answers without source proof, conflict checks, human verification, or privacy-safe family access.

**Anvay** (Sanskrit for *logical continuity and tracing back to the source*) bridges the gap between leaving the doctor's clinic and safely managing ongoing care at home—**without ever replacing the doctor or guessing.**

---

## High-Level Architecture

```mermaid
flowchart TB
    subgraph Client["Client Layer — Expo (React Native - JavaScript)"]
        M["Mobile App (Expo Go)<br/>Android & iOS"]
        W["Web App (Expo Web)<br/>Caregiver & Print PDF"]
    end

    subgraph API["Backend API — Python (FastAPI)"]
        RBAC["Auth & Granular RBAC Guard<br/>(JWT + bcrypt + Private Doc Lock)"]
        PII["PII Privacy Scrubber<br/>(Masks Names, Phones, IDs)"]

        subgraph Det["Deterministic Safety Engines (Pure Python)"]
            SP["Shorthand Parser<br/>(1-0-1 AC, HS, SOS)"]
            SN["Fuzzy Salt Normalizer<br/>(128-Drug Catalog + Combo Split)"]
            CE["6-Rule Conflict & Allergy Engine"]
            LT["Multi-Lab Trend Matcher"]
            RF["Red-Flag Symptom Guardrail<br/>(EN / HI / GU)"]
        end

        subgraph AI["AI / Vision Layer (Gemini Interactions API)"]
            EX["Structured Extraction<br/>(Confidence + Source Quote)"]
            QA["Grounded Multilingual Q&A<br/>(Citations Required)"]
        end
    end

    subgraph Data["Storage Layer"]
        DB["SQLite (SQLAlchemy)<br/>8 Core Tables + Drug Salt Catalog"]
        FS["Protected Local File Store<br/>(Served ONLY via RBAC API)"]
    end

    Client -->|HTTPS + JWT| RBAC
    RBAC --> PII
    PII --> AI
    RBAC --> Det
    Det --> DB
    AI --> DB
    RBAC --> FS
```

---

## Core Features (Zero Fluff, 6 Lean Screens)

1. **Human-Gated Document Upload & Verification Queue** — Upload prescriptions, lab reports, discharge summaries, or **post-visit verbal notes**. Every AI-extracted item shows its **confidence score** and **original source snippet** and waits as `pending` until a human confirms, edits, or rejects it.
2. **Longitudinal Conflict, Salt & Allergy Engine** — Pure Python deterministic checks across active medications and patient allergies:
   - `same_salt_duplicate` (e.g., *Glycomet 500* vs *Cetapin XR 500* = both *Metformin*)
   - `class_overlap` (e.g., *Atorva 10* vs *Rosuvas 10* = two *Statins*)
   - `dose_change` (`500mg` → `1000mg`)
   - `missing_chronic` (older active chronic med missing on a newer same-area prescription)
   - `allergy_match` (e.g., *Augmentin 625* for a *Penicillin*-allergic patient)
   - `unknown_salt` (explicitly flags unverified brands instead of guessing)
3. **Plain-Language Daily Routine & Follow-Up Checklist** — Translates doctor shorthand (`1-0-1 AC`, `0-0-1 HS`, `BD`, `SOS`, `Weekly`) into confirmed Morning/Afternoon/Night buckets plus one-time follow-up tests.
4. **Multi-Lab Trend Tracker & Explainer** — Matches aliases across different labs (`Glycosylated Hemoglobin` → `HbA1c`, `FBS` → `Fasting Blood Sugar`), reports **objective deltas + reference ranges** (never fake-diagnosing), and offers simple `EN / HI / GU` explanations with Read-Aloud.
5. **Multilingual Grounded Q&A & Deterministic Red-Flag Escalation** — Answers strictly from verified records with `[Doc#X]` citations. Emergency symptoms (in **English, Hindi, Hinglish, or Gujarati**) **short-circuit before the LLM**, show `108 / 112` + `Call Family Now`, and push a live **Urgent Alert** to the Caregiver Dashboard.
6. **Auto-Generated 1-Page Doctor Visit Card & Scoped Caregiver Hub** — Printable PDF clinic summary (allergies, active meds, conflicts, lab trends, symptoms, doctor questions) + real backend **RBAC** where private documents remain locked (`403 Forbidden`) from caregivers unless explicitly unlocked by the patient.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Mobile + Web App** | React Native (**Expo SDK 58**, JavaScript), `expo-document-picker`, `expo-speech` |
| **Backend API** | Python `3.14`, **FastAPI**, Pydantic v2, `bcrypt`, `PyJWT`, `httpx` |
| **Database** | **SQLite** via SQLAlchemy ORM (with `PRAGMA foreign_keys=ON`) |
| **AI / Vision** | Google Gemini Interactions API (`/v1beta/interactions`) with bounded retries & safe fallback |
| **Testing & Evals** | `pytest` (isolated temp DBs) + 20-case deterministic safety/accuracy benchmark |

---

## Verification & Evaluation Results

- **Automated Test Suite (`pytest`):** **`17 / 17 passed`** (auth, email validation, RBAC, PII scrubbing, shorthand parsing, upload security, verification gating, all 6 conflict rules, lab trend matching, multilingual red-flag escalation, emergency Q&A short-circuit, Visit Card, and Caregiver Dashboard).
- **20-Case Deterministic Eval Suite (`backend/evals/run_evals.py`):** **`20 / 20 PASSED (100.0%)`**
  - Salt Normalization & OCR Typo Robustness: `6/6`
  - Conflict & Allergy Safety Rules: `6/6`
  - Shorthand Parsing: `3/3`
  - Multi-Lab Aliases & Range Flags: `3/3`
  - PII Privacy Scrubber: `2/2`
- **Expo Web Production Bundle:** Compiled cleanly (`206 modules`, `463KB`, 0 errors).

---

## Quick Start

### 1. Backend Setup (FastAPI + SQLite)
```powershell
python -m venv backend\venv
backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Copy .env.example to .env and add your Gemini API key + JWT secret
Copy-Item backend\.env.example backend\.env

# Seed the 128-drug catalog, demo accounts, and realistic patient journey
Push-Location backend; .\venv\Scripts\python.exe -m app.seed --demo-journey; Pop-Location

# Start the API server (interactive docs at http://localhost:8000/docs)
backend\venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```

### 2. Mobile + Web App (Expo)
```powershell
cd mobile
npm install

# Run in browser (recommended for side-by-side Patient/Caregiver demo & Print PDF)
npx expo start --web

# Or run on your real phone with Expo Go
npx expo start
```
*(When testing on a physical phone, change the Backend API URL on the Welcome screen to your laptop's LAN IP, e.g. `http://192.168.1.10:8000`.)*

### 3. Run Tests & Benchmarks
```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests -v
backend\venv\Scripts\python.exe backend\evals\run_evals.py
```

---

## Demo Accounts
| Role | Email | Password |
| :--- | :--- | :--- |
| **Patient** (Ramesh Sharma, 62) | `ramesh@anvay.demo` | `AnvayDemo123!` |
| **Caregiver** (Priya Sharma, Daughter) | `priya@anvay.demo` | `AnvayDemo123!` |

*(Private documents are hidden from Priya by default to demonstrate backend RBAC enforcement.)*

---

## Safety & Privacy Disclaimer
Anvay is an informational and care-coordination prototype. It **does not** diagnose diseases, interpret clinical outcomes independently, or recommend starting, stopping, or changing medications. Always confirm medical decisions with a qualified healthcare professional. In an emergency, call **108 / 112** immediately.
