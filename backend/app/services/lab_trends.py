"""
lab_trends.py — Multi-Lab Test Name Normalization & Objective Trend Engine.

Safety Rule (Section 4G of Anvay):
Shows FACTUAL changes (value, unit, reference range, numeric delta) across dates
and labs — NEVER automatically declares "you improved!" or "your disease got worse."
"""

import json
import re
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Document, ExtractedItem

# Canonical test name -> common lab aliases (lowercase)
_LAB_ALIASES: dict[str, list[str]] = {
    "HbA1c": ["hba1c", "hb a1c", "a1c", "glycosylated hemoglobin", "glycated hemoglobin"],
    "Fasting Blood Sugar": ["fbs", "fasting blood sugar", "fasting glucose", "blood sugar fasting", "fbg"],
    "Post-Prandial Blood Sugar": ["ppbs", "pp blood sugar", "post prandial glucose", "pp glucose"],
    "Hemoglobin": ["hb", "hemoglobin", "haemoglobin"],
    "Serum Creatinine": ["creatinine", "serum creatinine", "s. creatinine", "s creatinine"],
    "Total Cholesterol": ["total cholesterol", "cholesterol total", "cholesterol"],
    "LDL Cholesterol": ["ldl", "ldl cholesterol", "ldl-c"],
    "HDL Cholesterol": ["hdl", "hdl cholesterol", "hdl-c"],
    "Triglycerides": ["triglycerides", "tg", "serum triglycerides"],
    "TSH": ["tsh", "thyroid stimulating hormone"],
    "eGFR": ["egfr", "estimated gfr"],
    "Vitamin D": ["vitamin d", "25-oh vitamin d", "vit d", "25 oh vit d"],
    "Vitamin B12": ["vitamin b12", "vit b12", "b12"],
}

_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
_RANGE_HYPHEN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[-–to]+\s*(\d+(?:\.\d+)?)")
_LESS_THAN_RE = re.compile(r"(?:<|<=|below|upto|up to)\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
_GREATER_THAN_RE = re.compile(r"(?:>|>=|above)\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


def normalize_lab_test_name(raw_name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (raw_name or "").strip().lower())
    for canonical, aliases in _LAB_ALIASES.items():
        if cleaned == canonical.lower() or cleaned in aliases:
            return canonical
        for alias in aliases:
            if len(alias) >= 4 and alias in cleaned:
                return canonical
    return (raw_name or "Unknown Test").strip()


def parse_numeric_value(raw_value) -> Optional[float]:
    if raw_value is None:
        return None
    m = _NUMBER_RE.search(str(raw_value))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def evaluate_reference_range(value: Optional[float], reference_range: Optional[str]) -> str:
    """
    Returns objective status against the lab's printed reference range:
      "below_range" | "within_range" | "above_range" | "unknown"
    """
    if value is None or not reference_range:
        return "unknown"

    rng = reference_range.strip()

    m_lt = _LESS_THAN_RE.search(rng)
    if m_lt:
        upper = float(m_lt.group(1))
        return "within_range" if value <= upper else "above_range"

    m_gt = _GREATER_THAN_RE.search(rng)
    if m_gt:
        lower = float(m_gt.group(1))
        return "within_range" if value >= lower else "below_range"

    m_pair = _RANGE_HYPHEN_RE.search(rng)
    if m_pair:
        low, high = float(m_pair.group(1)), float(m_pair.group(2))
        if value < low:
            return "below_range"
        if value > high:
            return "above_range"
        return "within_range"

    return "unknown"


def compute_lab_trends(
    db: Session,
    patient_id: int,
    include_private: bool = True,
) -> list[dict]:
    """
    Collects confirmed/edited lab results across all dates and labs, groups them
    by normalized test name, and computes objective factual deltas.
    """
    query = (
        db.query(ExtractedItem, Document)
        .join(Document, ExtractedItem.document_id == Document.id)
        .filter(
            Document.patient_id == patient_id,
            ExtractedItem.item_type == "lab_result",
            ExtractedItem.verification_status.in_(("confirmed", "edited")),
        )
    )
    if not include_private:
        query = query.filter(Document.is_private == False)  # noqa: E712

    rows = query.order_by(Document.doc_date.asc(), ExtractedItem.id.asc()).all()

    grouped: dict[str, list[dict]] = {}
    for item, doc in rows:
        data = json.loads(item.structured_json or "{}")
        canonical_name = normalize_lab_test_name(data.get("test_name", ""))
        num_val = parse_numeric_value(data.get("value"))
        unit = (data.get("unit") or "").strip()
        ref_range = (data.get("reference_range") or "").strip()
        range_status = evaluate_reference_range(num_val, ref_range)

        point = {
            "item_id": item.id,
            "document_id": doc.id,
            "document_title": doc.title,
            "lab_name": doc.source_name,
            "doc_date": doc.doc_date.isoformat(),
            "raw_test_name": data.get("test_name", canonical_name),
            "value_raw": str(data.get("value", "")),
            "value_num": num_val,
            "unit": unit,
            "reference_range": ref_range,
            "range_status": range_status,
            "source_quote": item.source_quote,
        }
        grouped.setdefault(canonical_name, []).append(point)

    trends: list[dict] = []
    for test_name, points in sorted(grouped.items()):
        latest = points[-1]
        previous = points[-2] if len(points) >= 2 else None

        delta_val = None
        delta_text = None
        # Only calculate numeric delta if units match (case-insensitive)
        if (
            previous is not None
            and latest["value_num"] is not None
            and previous["value_num"] is not None
            and (latest["unit"].lower() == previous["unit"].lower())
        ):
            delta_val = round(latest["value_num"] - previous["value_num"], 2)
            sign = "+" if delta_val > 0 else ""
            unit_part = f" {latest['unit']}" if latest["unit"] else ""
            direction = "higher" if delta_val > 0 else ("lower" if delta_val < 0 else "unchanged")
            delta_text = (
                f"{sign}{delta_val}{unit_part} ({direction} than {previous['doc_date']})"
                if delta_val != 0
                else f"No change from {previous['doc_date']}"
            )

        trends.append(
            {
                "test_name": test_name,
                "unit": latest["unit"],
                "reference_range": latest["reference_range"],
                "latest_value": latest["value_raw"],
                "latest_date": latest["doc_date"],
                "latest_range_status": latest["range_status"],
                "delta_value": delta_val,
                "delta_summary": delta_text,
                "doctor_question": (
                    f"My {test_name} is {latest['value_raw']} {latest['unit']} "
                    f"(lab reference: {latest['reference_range'] or 'not listed'}). "
                    f"How should I interpret this for my care plan?"
                ).replace("  ", " ").strip(),
                "readings": points,
            }
        )

    return trends
