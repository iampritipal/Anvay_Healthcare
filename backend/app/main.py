"""
main.py — Anvay FastAPI Backend Entry Point (Phase 1 Foundation).

Run locally with:
    backend\\venv\\Scripts\\uvicorn.exe app.main:app --reload

Interactive API docs will automatically be available at:
    http://localhost:8000/docs
"""

import json
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import CaregiverPermission, DrugSaltCatalog, PatientProfile, User
from app.schemas import (
    CaregiverPermissionResponse,
    CaregiverPermissionUpdate,
    DrugCatalogItem,
    LoginRequest,
    PatientProfileResponse,
    PatientProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security import (
    authorize_patient_access,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.seed import run_seed
from app.routers import care as care_router
from app.routers import documents as documents_router
from app.routers import safety as safety_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all SQLite tables on startup and seed catalog + demo accounts safely
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        run_seed(db)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="Verified, Traceable Care Coordination API for Patients & Families.",
    version="0.1.0",
    lifespan=lifespan,
)

# Allow Expo Web / local frontend dev servers to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Phase 2, Phase 3 & Phase 4 routers
app.include_router(documents_router.router)
app.include_router(care_router.router)
app.include_router(safety_router.router)


def _format_profile(profile: PatientProfile) -> PatientProfileResponse:
    return PatientProfileResponse(
        patient_id=profile.patient_id,
        age=profile.age,
        chronic_conditions=json.loads(profile.chronic_conditions_json or "[]"),
        allergies=json.loads(profile.allergies_json or "[]"),
        emergency_contact_name=profile.emergency_contact_name,
        emergency_contact_phone=profile.emergency_contact_phone,
        updated_at=profile.updated_at,
    )


# ---------------------------------------------------------------------------
# HEALTH CHECK
# ---------------------------------------------------------------------------
@app.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    catalog_count = db.query(DrugSaltCatalog).count()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "drug_catalog_count": catalog_count,
        "gemini_key_configured": bool(settings.GEMINI_API_KEY and "your_" not in settings.GEMINI_API_KEY),
    }


# ---------------------------------------------------------------------------
# AUTHENTICATION
# ---------------------------------------------------------------------------
@app.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    if db.query(User).filter(User.email == normalized_email).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        preferred_lang=payload.preferred_lang,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Every new patient gets an empty safety profile ready to fill
    if user.role == "patient":
        db.add(PatientProfile(patient_id=user.id))
        db.commit()

    token = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@app.post("/auth/login", response_model=TokenResponse, tags=["Auth"])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@app.get("/auth/me", response_model=UserResponse, tags=["Auth"])
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# PATIENT SAFETY PROFILE (Allergies, Chronic Conditions, Emergency Contact)
# ---------------------------------------------------------------------------
@app.get("/profile", response_model=PatientProfileResponse, tags=["Profile"])
def get_profile(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(db, current_user, patient_id)
    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == target_patient_id).first()
    if not profile:
        profile = PatientProfile(patient_id=target_patient_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return _format_profile(profile)


@app.put("/profile", response_model=PatientProfileResponse, tags=["Profile"])
def update_profile(
    payload: PatientProfileUpdate,
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Caregivers can only help edit a patient's profile if `can_upload_verify` is enabled
    target_patient_id, _ = authorize_patient_access(
        db,
        current_user,
        patient_id,
        required_permission="can_upload_verify" if current_user.role == "caregiver" else None,
    )
    profile = db.query(PatientProfile).filter(PatientProfile.patient_id == target_patient_id).first()
    if not profile:
        profile = PatientProfile(patient_id=target_patient_id)
        db.add(profile)

    profile.age = payload.age
    profile.chronic_conditions_json = json.dumps([c.strip() for c in payload.chronic_conditions if c.strip()])
    profile.allergies_json = json.dumps([a.strip() for a in payload.allergies if a.strip()])
    profile.emergency_contact_name = payload.emergency_contact_name
    profile.emergency_contact_phone = payload.emergency_contact_phone
    db.commit()
    db.refresh(profile)
    return _format_profile(profile)


# ---------------------------------------------------------------------------
# CAREGIVER PERMISSIONS (Patient-Controlled RBAC)
# ---------------------------------------------------------------------------
@app.get("/caregiver/permissions", response_model=list[CaregiverPermissionResponse], tags=["RBAC"])
def list_caregiver_permissions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "patient":
        rows = (
            db.query(CaregiverPermission)
            .filter(CaregiverPermission.patient_id == current_user.id)
            .all()
        )
    else:
        rows = (
            db.query(CaregiverPermission)
            .filter(CaregiverPermission.caregiver_id == current_user.id)
            .all()
        )

    result = []
    for row in rows:
        cg = db.query(User).filter(User.id == row.caregiver_id).first()
        if not cg:
            continue
        result.append(
            CaregiverPermissionResponse(
                id=row.id,
                patient_id=row.patient_id,
                caregiver_id=row.caregiver_id,
                caregiver_name=cg.name,
                caregiver_email=cg.email,
                can_view_meds=row.can_view_meds,
                can_view_labs=row.can_view_labs,
                can_view_conflicts=row.can_view_conflicts,
                can_view_private_docs=row.can_view_private_docs,
                can_upload_verify=row.can_upload_verify,
                updated_at=row.updated_at,
            )
        )
    return result


@app.put("/caregiver/permissions", response_model=CaregiverPermissionResponse, tags=["RBAC"])
def update_caregiver_permissions(
    payload: CaregiverPermissionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # ONLY the patient owns and can modify who gets access to their medical records!
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the patient can grant or modify caregiver permissions.",
        )

    caregiver = (
        db.query(User)
        .filter(User.email == payload.caregiver_email.strip().lower(), User.role == "caregiver")
        .first()
    )
    if not caregiver:
        raise HTTPException(status_code=404, detail="Caregiver account with this email not found.")

    perm = (
        db.query(CaregiverPermission)
        .filter(
            CaregiverPermission.patient_id == current_user.id,
            CaregiverPermission.caregiver_id == caregiver.id,
        )
        .first()
    )
    if not perm:
        perm = CaregiverPermission(patient_id=current_user.id, caregiver_id=caregiver.id)
        db.add(perm)

    perm.can_view_meds = payload.can_view_meds
    perm.can_view_labs = payload.can_view_labs
    perm.can_view_conflicts = payload.can_view_conflicts
    perm.can_view_private_docs = payload.can_view_private_docs
    perm.can_upload_verify = payload.can_upload_verify
    db.commit()
    db.refresh(perm)

    return CaregiverPermissionResponse(
        id=perm.id,
        patient_id=perm.patient_id,
        caregiver_id=perm.caregiver_id,
        caregiver_name=caregiver.name,
        caregiver_email=caregiver.email,
        can_view_meds=perm.can_view_meds,
        can_view_labs=perm.can_view_labs,
        can_view_conflicts=perm.can_view_conflicts,
        can_view_private_docs=perm.can_view_private_docs,
        can_upload_verify=perm.can_upload_verify,
        updated_at=perm.updated_at,
    )


# ---------------------------------------------------------------------------
# DRUG SALT CATALOG SEARCH (Verify our seeded real lookup dataset)
# ---------------------------------------------------------------------------
@app.get("/catalog/search", response_model=list[DrugCatalogItem], tags=["Drug Catalog"])
def search_drug_catalog(
    q: str = Query(..., min_length=2, description="Brand name or generic salt to search"),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip().lower()}%"
    items = (
        db.query(DrugSaltCatalog)
        .filter(
            (DrugSaltCatalog.brand_normalized.like(term))
            | (DrugSaltCatalog.generic_salt.ilike(term))
            | (DrugSaltCatalog.drug_class.ilike(term))
        )
        .limit(20)
        .all()
    )
    return [DrugCatalogItem.model_validate(item) for item in items]
