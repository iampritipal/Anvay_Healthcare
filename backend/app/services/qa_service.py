"""
qa_service.py — Grounded Multilingual Q&A & Plain-Language Lab Explainer.

Strict Safety & Grounding Rules:
1. Checks deterministic `red_flag_engine` FIRST on every question. If urgent,
   immediately returns emergency guidance WITHOUT calling the LLM.
2. Builds a context block ONLY from the patient's confirmed records that the
   caller is authorized to see (respects `is_private` & RBAC!).
3. Masks PII before calling Gemini.
4. Returns source citations (`document_id`, `title`, `date`) so the user can
   verify every answer back to the original document.
5. Never diagnoses or tells a patient to start/stop/change medication doses.
"""

import json
from typing import Optional

from sqlalchemy.orm import Session

from app.models import ActiveMedication, Conflict, Document, ExtractedItem
from app.services.ai_extractor import ExtractionError, call_gemini_interactions
from app.services.pii_scrubber import scrub_pii
from app.services.red_flag_engine import check_red_flag_symptom

_LANG_NAMES = {
    "en": "simple, everyday English",
    "hi": "simple, everyday Hindi (Devanagari script)",
    "gu": "simple, everyday Gujarati (Gujarati script)",
}


def build_grounded_context(
    db: Session,
    patient_id: int,
    include_private: bool = False,
    allow_meds: bool = True,
    allow_labs: bool = True,
    allow_conflicts: bool = True,
) -> tuple[str, list[dict]]:
    """
    Constructs a strictly scoped, citation-tagged context string from the
    patient's SQLite records. Returns (context_text, available_citations).
    """
    lines: list[str] = []
    citations_map: dict[int, dict] = {}

    def _add_citation(doc: Optional[Document]) -> str:
        if not doc:
            return "[Source: Manual Entry]"
        citations_map[doc.id] = {
            "document_id": doc.id,
            "title": doc.title,
            "doc_date": doc.doc_date.isoformat(),
            "doc_type": doc.doc_type,
        }
        return f"[Doc#{doc.id}: {doc.title} ({doc.doc_date.isoformat()})]"

    if allow_meds:
        meds = (
            db.query(ActiveMedication)
            .filter(ActiveMedication.patient_id == patient_id, ActiveMedication.is_active == True)  # noqa: E712
            .all()
        )
        for m in meds:
            doc = db.query(Document).filter(Document.id == m.source_document_id).first() if m.source_document_id else None
            if doc and doc.is_private and not include_private:
                continue
            cite = _add_citation(doc)
            lines.append(
                f"MED: {m.brand_name} | Salt: {m.generic_salt or 'Unverified'} | "
                f"Dose: {m.dosage or 'N/A'} | Timing: {m.plain_instructions or m.frequency_raw or 'N/A'} {cite}"
            )

    if allow_labs:
        lab_q = (
            db.query(ExtractedItem, Document)
            .join(Document, ExtractedItem.document_id == Document.id)
            .filter(
                Document.patient_id == patient_id,
                ExtractedItem.item_type == "lab_result",
                ExtractedItem.verification_status.in_(("confirmed", "edited")),
            )
        )
        if not include_private:
            lab_q = lab_q.filter(Document.is_private == False)  # noqa: E712
        for item, doc in lab_q.order_by(Document.doc_date.desc()).limit(30).all():
            data = json.loads(item.structured_json or "{}")
            cite = _add_citation(doc)
            lines.append(
                f"LAB: {data.get('test_name', 'Test')} = {data.get('value', '')} {data.get('unit', '')} "
                f"(Ref: {data.get('reference_range', 'N/A')}) {cite}"
            )

    if allow_conflicts:
        c_rows = (
            db.query(Conflict)
            .filter(Conflict.patient_id == patient_id, Conflict.status != "resolved")
            .all()
        )
        for c in c_rows:
            lines.append(f"CONFLICT ({c.severity}): {c.title} — {c.explanation}")

    context_text = "\n".join(lines) if lines else "No confirmed medical records available yet."
    return scrub_pii(context_text).scrubbed_text, list(citations_map.values())


def answer_grounded_question(
    db: Session,
    patient_id: int,
    question: str,
    lang: str = "en",
    include_private: bool = False,
    allow_meds: bool = True,
    allow_labs: bool = True,
    allow_conflicts: bool = True,
) -> dict:
    """Answers a patient/caregiver question grounded strictly in their records."""
    target_lang = lang if lang in _LANG_NAMES else "en"

    # 1. Safety Gate FIRST — never let an LLM handle an emergency symptom!
    red_flag = check_red_flag_symptom(question, lang=target_lang)
    if red_flag.is_red_flag:
        return {
            "answer": red_flag.guidance,
            "is_red_flag": True,
            "matched_rule": red_flag.matched_rule,
            "language": target_lang,
            "citations": [],
            "disclaimer": "Emergency safety guidance triggered automatically. Contact 108 / 112 immediately.",
            "used_fallback": False,
        }

    context_text, citations = build_grounded_context(
        db=db,
        patient_id=patient_id,
        include_private=include_private,
        allow_meds=allow_meds,
        allow_labs=allow_labs,
        allow_conflicts=allow_conflicts,
    )

    clean_q = scrub_pii(question).scrubbed_text
    prompt = f"""You are Anvay, a careful healthcare understanding assistant.
Answer the user's question in {_LANG_NAMES[target_lang]}.

STRICT RULES:
1. Base your answer ONLY on the patient's verified records below.
2. When mentioning a medicine or lab value, cite its [Doc#X] tag.
3. If the records do not contain the answer, clearly say you do not have that information.
4. NEVER diagnose diseases, declare a patient "cured/improved", or advise starting/stopping/changing doses.
5. Keep the answer concise (3-5 short sentences) and easy for an elderly patient to understand.

VERIFIED PATIENT RECORDS:
{context_text}

QUESTION:
{clean_q}
"""

    used_fallback = False
    try:
        answer = call_gemini_interactions([{"type": "text", "text": prompt}], timeout_seconds=30.0, max_retries=1)
    except ExtractionError:
        used_fallback = True
        answer = (
            "I could not reach the AI explanation service right now, so here are your relevant verified records:\n"
            + context_text[:600]
        )

    return {
        "answer": answer,
        "is_red_flag": False,
        "matched_rule": None,
        "language": target_lang,
        "citations": citations,
        "disclaimer": (
            "For understanding only — Anvay does not diagnose or replace your doctor. "
            "Always confirm treatment decisions with a qualified healthcare professional."
        ),
        "used_fallback": used_fallback,
    }


def explain_lab_item_plain(item: ExtractedItem, doc: Document, lang: str = "en") -> dict:
    """Generates a plain-language, non-diagnostic explanation for a single lab result."""
    target_lang = lang if lang in _LANG_NAMES else "en"
    data = json.loads(item.structured_json or "{}")
    test_name = data.get("test_name", "Lab test")
    value = data.get("value", "")
    unit = data.get("unit", "")
    ref_range = data.get("reference_range", "not specified")

    prompt = f"""Explain the following lab test result in {_LANG_NAMES[target_lang]} in 2-3 very simple sentences:
- Test: {test_name}
- Recorded Value: {value} {unit}
- Lab Reference Range: {ref_range}

STRICT SAFETY RULES:
- Explain what this test generally measures in everyday words.
- Compare the recorded number factually to the printed reference range.
- DO NOT diagnose a disease, tell the patient they improved/worsened, or suggest medication changes.
- End with one gentle question the patient can ask their doctor.
"""
    used_fallback = False
    try:
        explanation = call_gemini_interactions([{"type": "text", "text": prompt}], timeout_seconds=25.0, max_retries=1)
    except ExtractionError:
        used_fallback = True
        explanation = (
            f"{test_name} was recorded as {value} {unit} on {doc.doc_date.isoformat()} "
            f"(lab reference range: {ref_range}). Ask your doctor what this result means for your health."
        )

    return {
        "item_id": item.id,
        "test_name": test_name,
        "value": str(value),
        "unit": str(unit),
        "reference_range": str(ref_range),
        "language": target_lang,
        "explanation": explanation,
        "source": {
            "document_id": doc.id,
            "title": doc.title,
            "doc_date": doc.doc_date.isoformat(),
            "source_quote": item.source_quote,
        },
        "used_fallback": used_fallback,
    }
