"""
ai_extractor.py — Structured Extraction Service using Gemini Interactions API.

Design Principles (for Microsoft Interview & Patient Safety):
1. Calls the configured `/v1beta/interactions` endpoint with `x-goog-api-key`.
2. Sends multimodal input using the official format:
      [{"type": "text", "text": ...}, {"type": "image"|"document", "mime_type": ..., "data": <b64>}]
3. Demands strict JSON output with `source_quote` and `confidence` (0.0 to 1.0)
   for EVERY extracted item.
4. Validates every AI output with Pydantic before it ever touches SQLite.
5. Never silently invents medical data if the AI service is temporarily unavailable
   (retries transient 503/429 errors, then raises a clear ExtractionError).
"""

import base64
import json
import re
import time
from typing import Literal, Optional

import httpx
from pydantic import BaseModel, Field, field_validator

from app.config import settings
from app.services.pii_scrubber import scrub_pii

CONFIDENCE_THRESHOLD = 0.80


class ExtractionError(RuntimeError):
    """Raised when the AI extraction provider fails or returns invalid output."""


class ExtractedItemPayload(BaseModel):
    item_type: Literal["medication", "lab_result", "follow_up"]
    structured: dict
    source_quote: str = Field(default="")
    confidence: float = Field(default=0.75)

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, value: float) -> float:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return 0.5
        return max(0.0, min(1.0, v))


class ExtractionResult(BaseModel):
    items: list[ExtractedItemPayload] = Field(default_factory=list)
    redactions_applied: dict[str, int] = Field(default_factory=dict)
    raw_model: str = ""


def _build_extraction_prompt(doc_type: str, extra_text: str = "") -> str:
    base_rules = """
You are a careful medical document extraction assistant for Anvay.
You support ANY disease or medical specialty (diabetes, cardiac, liver/LFT, kidney/KFT,
CBC/hematology, thyroid, respiratory, infectious disease like dengue/malaria/typhoid,
orthopedics, dermatology, neurology, pathology, urine/culture, discharge summaries).
Your job is ONLY to extract facts explicitly written in the input—NEVER diagnose,
NEVER guess unreadable doses, and NEVER invent medicines or values.

Return ONLY a valid JSON object matching this exact structure (no markdown, no explanation):
{
  "items": [
    {
      "item_type": "medication" | "lab_result" | "follow_up",
      "structured": { ... },
      "source_quote": "exact short line or phrase copied from the document",
      "confidence": 0.0 to 1.0
    }
  ]
}

Rules for `structured` based on `item_type`:
- For "medication":
  {
    "brand_name": "string",
    "dosage": "string (e.g. 500mg, 10mg, or empty if unreadable)",
    "frequency_raw": "string (e.g. 1-0-1 AC, OD, BD, HS, SOS)",
    "duration_days": integer or null,
    "is_chronic": true or false
  }
- For "lab_result":
  {
    "test_name": "string (exact test name, e.g. HbA1c, SGPT, Platelets, Dengue NS1, CRP, TSH)",
    "value": "exact numeric OR qualitative value as string (e.g. 7.4, Positive, Negative, Non-reactive)",
    "unit": "string (e.g. %, mg/dL, g/dL, U/L, /uL, or empty for qualitative tests)",
    "reference_range": "string (e.g. < 5.7%, 70-100, Negative)"
  }
- For "follow_up":
  {
    "task": "string (e.g. Repeat KFT blood test, Review in Cardiology OPD, Walk 20 mins daily)",
    "due_hint": "string (e.g. after 10 days, after 3 weeks, daily, or empty)"
  }

Confidence rule:
- Lower confidence (< 0.75) if handwriting is blurry, a digit could be misread (like 5 vs 50),
  or any field is missing/ambiguous.
"""
    context = f"\nDocument type: {doc_type}\n"
    if extra_text:
        context += f"Patient/Doctor note text (PII scrubbed):\n{extra_text}\n"
    return base_rules + context


def _extract_text_from_interactions_response(data: dict) -> str:
    """Safely pulls generated text from Gemini Interactions API response shapes."""
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"].strip()

    text_parts: list[str] = []

    # 1. Official Interactions API v1beta format: steps[i].content[j].text
    for step in data.get("steps") or []:
        if not isinstance(step, dict):
            continue
        if step.get("type") == "thought":
            continue
        if isinstance(step.get("content"), list):
            for part in step["content"]:
                if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
        elif isinstance(step.get("text"), str):
            text_parts.append(step["text"])

    if text_parts:
        return "\n".join(text_parts).strip()

    # 2. Alternate `outputs` shape
    for item in data.get("outputs") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "text" and isinstance(item.get("text"), str):
            text_parts.append(item["text"])
        elif isinstance(item.get("content"), list):
            for part in item["content"]:
                if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
        elif isinstance(item.get("text"), str):
            text_parts.append(item["text"])

    if text_parts:
        return "\n".join(text_parts).strip()

    # 3. Fallback in case an endpoint returns generateContent `candidates` format
    for cand in data.get("candidates") or []:
        content = cand.get("content") or {}
        for part in content.get("parts") or []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                text_parts.append(part["text"])

    return "\n".join(text_parts).strip()


def _parse_json_strict(raw_text: str) -> dict:
    """Strips optional ```json fences and parses the JSON object strictly."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ExtractionError(f"AI returned malformed JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ExtractionError("AI response JSON must be an object with an 'items' list.")
    return parsed


def call_gemini_interactions(
    input_parts: list[dict],
    timeout_seconds: float = 45.0,
    max_retries: int = 2,
) -> str:
    """Calls Gemini `/v1beta/interactions` with bounded retries on 429/503."""
    if not settings.GEMINI_API_KEY or "your_" in settings.GEMINI_API_KEY:
        raise ExtractionError("GEMINI_API_KEY is not configured in backend/.env.")

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.GEMINI_API_KEY,
    }
    payload = {
        "model": settings.GEMINI_MODEL,
        "input": input_parts,
    }

    last_error: Optional[str] = None
    for attempt in range(max_retries + 1):
        try:
            response = httpx.post(
                settings.GEMINI_INTERACTIONS_URL,
                headers=headers,
                json=payload,
                timeout=timeout_seconds,
            )
        except httpx.RequestError as exc:
            last_error = f"Network error calling Gemini API: {exc}"
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise ExtractionError(last_error) from exc

        if response.status_code in (429, 503):
            last_error = f"Gemini service temporarily busy (HTTP {response.status_code}). Please retry shortly."
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise ExtractionError(last_error)

        if response.status_code >= 400:
            raise ExtractionError(
                f"Gemini API error (HTTP {response.status_code}): {response.text[:300]}"
            )

        data = response.json()
        text = _extract_text_from_interactions_response(data)
        if not text:
            raise ExtractionError("Gemini API returned an empty response.")
        return text

    raise ExtractionError(last_error or "Gemini extraction failed.")


def extract_from_document(
    doc_type: str,
    file_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None,
    raw_text: Optional[str] = None,
) -> ExtractionResult:
    """
    Runs PII scrubbing on any text, sends text + optional image/PDF to Gemini,
    and returns validated structured items ready for the Verification Queue.
    """
    scrub_result = scrub_pii(raw_text or "")
    prompt = _build_extraction_prompt(doc_type=doc_type, extra_text=scrub_result.scrubbed_text)

    parts: list[dict] = [{"type": "text", "text": prompt}]
    if file_bytes and mime_type:
        encoded = base64.b64encode(file_bytes).decode("ascii")
        part_type = "document" if mime_type == "application/pdf" else "image"
        parts.append({"type": part_type, "mime_type": mime_type, "data": encoded})

    ai_text = call_gemini_interactions(parts)
    parsed = _parse_json_strict(ai_text)

    validated_items: list[ExtractedItemPayload] = []
    for raw_item in parsed.get("items") or []:
        if not isinstance(raw_item, dict):
            continue
        try:
            validated_items.append(ExtractedItemPayload.model_validate(raw_item))
        except Exception:
            # Skip malformed single item rather than crashing the whole document
            continue

    return ExtractionResult(
        items=validated_items,
        redactions_applied=scrub_result.redactions,
        raw_model=settings.GEMINI_MODEL,
    )
