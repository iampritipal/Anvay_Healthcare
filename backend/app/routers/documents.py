"""
documents.py — Document Upload, Protected File Serving, Verbal Notes, & Verification Queue.

Key Engineering & Security Safeguards:
1. File uploads are restricted by MIME type & size (max 10 MB).
2. Saved files use random UUID names inside `backend/data/uploads/` (prevents path traversal).
3. Files are NEVER served from a public static folder — `GET /documents/{id}/file`
   enforces JWT + RBAC + `is_private` checks on every single download!
4. AI-extracted items start as `verification_status = "pending"`. Nothing enters
   `active_medications` until a human confirms or edits it via `POST /items/{id}/verify`.
"""

import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    ActiveMedication,
    Document,
    DrugSaltCatalog,
    ExtractedItem,
    User,
)
from app.schemas import (
    DocumentDetailResponse,
    DocumentPrivacyUpdate,
    DocumentSummaryResponse,
    ExtractedItemResponse,
    PendingItemResponse,
    VerbalNoteRequest,
    VerifyItemRequest,
)
from app.security import authorize_patient_access, get_current_user
from app.services.ai_extractor import (
    CONFIDENCE_THRESHOLD,
    ExtractionError,
    extract_from_document,
)
from app.services.conflict_engine import detect_missing_chronic_meds, evaluate_medication_conflicts
from app.services.salt_normalizer import normalize_drug_name
from app.services.shorthand_parser import parse_frequency_shorthand

router = APIRouter(tags=["Documents & Verification"])

ALLOWED_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}
ALLOWED_DOC_TYPES = {"prescription", "lab_report", "discharge"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def _lookup_salt(db: Session, brand_name: str) -> Optional[DrugSaltCatalog]:
    """Quick exact/prefix salt lookup when a confirmed medicine enters ActiveMedication."""
    if not brand_name:
        return None
    norm = brand_name.strip().lower()
    exact = db.query(DrugSaltCatalog).filter(DrugSaltCatalog.brand_normalized == norm).first()
    if exact:
        return exact
    # Fallback: check if the catalog brand starts with or is contained inside the extracted name
    first_word = norm.split()[0] if norm.split() else norm
    if len(first_word) >= 3:
        return (
            db.query(DrugSaltCatalog)
            .filter(DrugSaltCatalog.brand_normalized.like(f"{first_word}%"))
            .first()
        )
    return None


def _format_item(item: ExtractedItem) -> ExtractedItemResponse:
    return ExtractedItemResponse(
        id=item.id,
        document_id=item.document_id,
        item_type=item.item_type,
        structured=json.loads(item.structured_json or "{}"),
        source_quote=item.source_quote,
        confidence=item.confidence,
        needs_verification=item.confidence < CONFIDENCE_THRESHOLD or item.verification_status == "pending",
        verification_status=item.verification_status,
        verified_at=item.verified_at,
    )


def _format_doc_summary(doc: Document) -> DocumentSummaryResponse:
    pending_count = sum(1 for i in doc.extracted_items if i.verification_status == "pending")
    return DocumentSummaryResponse(
        id=doc.id,
        patient_id=doc.patient_id,
        title=doc.title,
        doc_type=doc.doc_type,
        doc_date=doc.doc_date,
        source_name=doc.source_name,
        mime_type=doc.mime_type,
        is_private=doc.is_private,
        status=doc.status,
        has_file=bool(doc.file_path),
        item_count=len(doc.extracted_items),
        pending_count=pending_count,
        created_at=doc.created_at,
    )


def _assert_doc_access(db: Session, current_user: User, doc: Document) -> None:
    """Checks both patient-link RBAC and the document's `is_private` lock."""
    required_perm = "can_view_private_docs" if (current_user.role == "caregiver" and doc.is_private) else None
    authorize_patient_access(db, current_user, doc.patient_id, required_permission=required_perm)


def _parse_doc_date(doc_date_str: Optional[str]) -> date:
    if not doc_date_str:
        return date.today()
    try:
        return date.fromisoformat(doc_date_str)
    except ValueError:
        raise HTTPException(status_code=400, detail="doc_date must be in YYYY-MM-DD format.")


# ---------------------------------------------------------------------------
# UPLOAD PRESCRIPTION / LAB REPORT / DISCHARGE SUMMARY
# ---------------------------------------------------------------------------
@router.post("/documents/upload", response_model=DocumentDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    doc_type: str = Form(...),
    doc_date: Optional[str] = Form(default=None),
    source_name: Optional[str] = Form(default=None),
    is_private: bool = Form(default=False),
    patient_id: Optional[int] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(
        db,
        current_user,
        patient_id,
        required_permission="can_upload_verify" if current_user.role == "caregiver" else None,
    )

    if doc_type not in ALLOWED_DOC_TYPES:
        raise HTTPException(status_code=400, detail=f"doc_type must be one of {sorted(ALLOWED_DOC_TYPES)}.")

    mime_type = (file.content_type or "").lower()
    if mime_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{mime_type}'. Allowed: JPG, PNG, WEBP, PDF.",
        )

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 10 MB limit.")

    parsed_date = _parse_doc_date(doc_date)

    # Save with random UUID filename inside private uploads dir (zero path traversal risk!)
    ext = ALLOWED_MIME_TYPES[mime_type]
    safe_filename = f"{uuid.uuid4().hex}{ext}"
    file_path = settings.UPLOAD_DIR / safe_filename
    file_path.write_bytes(file_bytes)

    try:
        extraction = extract_from_document(
            doc_type=doc_type,
            file_bytes=file_bytes,
            mime_type=mime_type,
        )
    except ExtractionError as exc:
        # Remove orphan file if AI extraction fails completely
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    doc = Document(
        patient_id=target_patient_id,
        uploaded_by=current_user.id,
        title=title.strip()[:200],
        doc_type=doc_type,
        doc_date=parsed_date,
        source_name=source_name.strip()[:160] if source_name else None,
        file_path=str(file_path),
        mime_type=mime_type,
        is_private=is_private if current_user.role == "patient" else False,
        status="processed",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Save every extracted item as "pending" — human MUST verify before becoming active!
    for payload_item in extraction.items:
        db.add(
            ExtractedItem(
                document_id=doc.id,
                item_type=payload_item.item_type,
                structured_json=json.dumps(payload_item.structured),
                source_quote=payload_item.source_quote,
                confidence=payload_item.confidence,
                verification_status="pending",
            )
        )
    db.commit()
    db.refresh(doc)

    return DocumentDetailResponse(
        **_format_doc_summary(doc).model_dump(),
        raw_text=doc.raw_text,
        items=[_format_item(i) for i in doc.extracted_items],
        redactions_applied=extraction.redactions_applied,
    )


# ---------------------------------------------------------------------------
# POST-VISIT VERBAL NOTE (Reuses the exact same Extraction & Verification Queue)
# ---------------------------------------------------------------------------
@router.post("/documents/verbal-note", response_model=DocumentDetailResponse, status_code=status.HTTP_201_CREATED)
def create_verbal_note(
    payload: VerbalNoteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, _ = authorize_patient_access(
        db,
        current_user,
        payload.patient_id,
        required_permission="can_upload_verify" if current_user.role == "caregiver" else None,
    )
    parsed_date = _parse_doc_date(payload.doc_date)

    try:
        extraction = extract_from_document(doc_type="verbal_note", raw_text=payload.note_text)
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))

    doc = Document(
        patient_id=target_patient_id,
        uploaded_by=current_user.id,
        title=payload.title.strip()[:200],
        doc_type="verbal_note",
        doc_date=parsed_date,
        source_name=payload.source_name.strip()[:160] if payload.source_name else "Doctor Verbal Advice",
        raw_text=payload.note_text.strip(),
        is_private=payload.is_private if current_user.role == "patient" else False,
        status="processed",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    for payload_item in extraction.items:
        db.add(
            ExtractedItem(
                document_id=doc.id,
                item_type=payload_item.item_type,
                structured_json=json.dumps(payload_item.structured),
                source_quote=payload_item.source_quote,
                confidence=payload_item.confidence,
                verification_status="pending",
            )
        )
    db.commit()
    db.refresh(doc)

    return DocumentDetailResponse(
        **_format_doc_summary(doc).model_dump(),
        raw_text=doc.raw_text,
        items=[_format_item(i) for i in doc.extracted_items],
        redactions_applied=extraction.redactions_applied,
    )


# ---------------------------------------------------------------------------
# LIST / DETAIL / PROTECTED FILE SERVING / PRIVACY TOGGLE
# ---------------------------------------------------------------------------
@router.get("/documents", response_model=list[DocumentSummaryResponse])
def list_documents(
    patient_id: Optional[int] = Query(default=None),
    doc_type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, patient_id)
    query = db.query(Document).filter(Document.patient_id == target_patient_id)

    if doc_type:
        query = query.filter(Document.doc_type == doc_type)

    # Strictly exclude private docs from caregivers without explicit permission
    if current_user.role == "caregiver" and (not permission or not permission.can_view_private_docs):
        query = query.filter(Document.is_private == False)  # noqa: E712

    docs = query.order_by(Document.doc_date.desc(), Document.created_at.desc()).all()
    return [_format_doc_summary(d) for d in docs]


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document_detail(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    _assert_doc_access(db, current_user, doc)
    return DocumentDetailResponse(
        **_format_doc_summary(doc).model_dump(),
        raw_text=doc.raw_text,
        items=[_format_item(i) for i in doc.extracted_items],
        redactions_applied={},
    )


@router.get("/documents/{document_id}/file")
def get_document_file(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    _assert_doc_access(db, current_user, doc)

    if not doc.file_path:
        raise HTTPException(status_code=404, detail="This document has no attached file.")

    resolved_path = Path(doc.file_path).resolve()
    # Defense-in-depth: guarantee file stays strictly inside UPLOAD_DIR
    if settings.UPLOAD_DIR.resolve() not in resolved_path.parents or not resolved_path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found.")

    return FileResponse(path=str(resolved_path), media_type=doc.mime_type or "application/octet-stream")


@router.patch("/documents/{document_id}/privacy", response_model=DocumentSummaryResponse)
def update_document_privacy(
    document_id: int,
    payload: DocumentPrivacyUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "patient":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the patient can change a document's privacy setting.",
        )

    doc = db.query(Document).filter(Document.id == document_id, Document.patient_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    doc.is_private = payload.is_private
    db.commit()
    db.refresh(doc)
    return _format_doc_summary(doc)


# ---------------------------------------------------------------------------
# HUMAN-IN-THE-LOOP VERIFICATION QUEUE
# ---------------------------------------------------------------------------
@router.get("/items/pending", response_model=list[PendingItemResponse])
def list_pending_items(
    patient_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_patient_id, permission = authorize_patient_access(db, current_user, patient_id)
    query = (
        db.query(ExtractedItem, Document)
        .join(Document, ExtractedItem.document_id == Document.id)
        .filter(
            Document.patient_id == target_patient_id,
            ExtractedItem.verification_status == "pending",
        )
    )

    if current_user.role == "caregiver" and (not permission or not permission.can_view_private_docs):
        query = query.filter(Document.is_private == False)  # noqa: E712

    rows = query.order_by(Document.doc_date.desc(), ExtractedItem.id.asc()).all()
    return [
        PendingItemResponse(
            **_format_item(item).model_dump(),
            document_title=doc.title,
            doc_type=doc.doc_type,
            doc_date=doc.doc_date,
            has_file=bool(doc.file_path),
        )
        for item, doc in rows
    ]


@router.post("/items/{item_id}/verify", response_model=ExtractedItemResponse)
def verify_extracted_item(
    item_id: int,
    payload: VerifyItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(ExtractedItem).filter(ExtractedItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Extracted item not found.")

    doc = db.query(Document).filter(Document.id == item.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Parent document not found.")

    required_perm = None
    if current_user.role == "caregiver":
        if doc.is_private:
            required_perm = "can_view_private_docs"
        else:
            required_perm = "can_upload_verify"
    authorize_patient_access(db, current_user, doc.patient_id, required_permission=required_perm)

    if payload.action == "reject":
        item.verification_status = "rejected"
    elif payload.action == "edit":
        if not payload.updated_structured:
            raise HTTPException(status_code=400, detail="updated_structured is required when action is 'edit'.")
        item.structured_json = json.dumps(payload.updated_structured)
        item.verification_status = "edited"
    else:
        item.verification_status = "confirmed"

    item.verified_by = current_user.id
    item.verified_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)

    # Promote confirmed/edited medication into `active_medications` with source provenance,
    # fuzzy salt normalization, and AUTOMATIC conflict + allergy + missing-chronic checks!
    if item.item_type == "medication" and item.verification_status in ("confirmed", "edited"):
        data = json.loads(item.structured_json or "{}")
        brand = (data.get("brand_name") or "").strip()
        if brand:
            existing = (
                db.query(ActiveMedication)
                .filter(ActiveMedication.source_item_id == item.id)
                .first()
            )
            parsed_sched = parse_frequency_shorthand(data.get("frequency_raw"))
            norm = normalize_drug_name(db, brand)
            if not existing:
                active_med = ActiveMedication(
                    patient_id=doc.patient_id,
                    source_item_id=item.id,
                    source_document_id=doc.id,
                    brand_name=brand,
                    generic_salt=norm.generic_salt,
                    drug_class=norm.drug_class,
                    dosage=(data.get("dosage") or None),
                    frequency_raw=(data.get("frequency_raw") or None),
                    schedule_buckets_json=json.dumps(parsed_sched.schedule_buckets),
                    plain_instructions=parsed_sched.plain_instructions,
                    is_chronic=bool(data.get("is_chronic", True if not data.get("duration_days") else False)),
                    is_active=True,
                    is_unknown_salt=norm.is_unknown_salt,
                    start_date=doc.doc_date,
                )
                db.add(active_med)
                db.commit()
                db.refresh(active_med)
            else:
                active_med = existing

            # Run deterministic safety rules right after confirmation
            evaluate_medication_conflicts(db, active_med)
            detect_missing_chronic_meds(db, doc.id)

    # Update parent document status if all items are verified
    all_items = db.query(ExtractedItem).filter(ExtractedItem.document_id == doc.id).all()
    if all_items and all(i.verification_status != "pending" for i in all_items):
        doc.status = "verified"
        db.commit()

    return _format_item(item)
