"""
salt_normalizer.py — Fuzzy brand-to-generic-salt normalizer using our SQLite catalog.

Handles messy real-world prescription strings and OCR typos like:
  - "Tab. Glycomet 500mg"  -> Metformin (Biguanide)
  - "Glycomt 500"          -> Metformin (fuzzy OCR match!)
  - "Tab Cetapin XR 500"   -> Metformin (Biguanide)
  - "Glycomet GP 1"        -> Glimepiride + Metformin (splits both salts!)
  - "UnknownXYZ 50mg"      -> is_unknown_salt = True (NEVER guesses!)
"""

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Optional

from sqlalchemy.orm import Session

from app.models import DrugSaltCatalog

# Prefixes & dosage-form noise commonly seen in prescriptions
_NOISE_PREFIX_RE = re.compile(
    r"^(?:tab\.?|tablet|cap\.?|capsule|inj\.?|injection|syp\.?|syrup|drop|drops|ointment|gel|susp\.?)\s+",
    re.IGNORECASE,
)
_UNIT_NOISE_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:mg|mcg|g|ml|iu|%)\b", re.IGNORECASE)
_FORM_NOISE_RE = re.compile(r"\b(?:xr|sr|er|mr|dr|cr|pr|od|bd|tds|hs|sos|ip|bp|usp)\b", re.IGNORECASE)

FUZZY_MATCH_THRESHOLD = 0.78


@dataclass
class NormalizedDrug:
    query_name: str
    matched_brand: Optional[str] = None
    generic_salt: Optional[str] = None
    salt_components: list[str] = field(default_factory=list)
    drug_class: Optional[str] = None
    class_components: list[str] = field(default_factory=list)
    therapeutic_area: Optional[str] = None
    allergy_group: Optional[str] = None
    is_chronic_common: bool = True
    is_unknown_salt: bool = True
    match_method: str = "unmatched"   # exact | salt_direct | base_prefix | fuzzy | unmatched
    match_score: float = 0.0


def clean_brand_text(raw_name: str) -> str:
    """Strips prefixes like 'Tab.' and unit suffixes like 'mg' for reliable matching."""
    text = (raw_name or "").strip().lower()
    text = _NOISE_PREFIX_RE.sub("", text)
    text = _UNIT_NOISE_RE.sub(r"\1", text)
    text = re.sub(r"[^a-z0-9+/\s.]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _strip_strength_and_forms(text: str) -> str:
    """Extracts just the core alphabetic brand stem (e.g. 'cetapin xr 500' -> 'cetapin')."""
    t = _FORM_NOISE_RE.sub(" ", text)
    t = re.sub(r"\b\d+(?:\.\d+)?(?:/\d+(?:\.\d+)?)?\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def split_components(value: Optional[str]) -> list[str]:
    """Splits combo strings like 'Glimepiride + Metformin' into lowercase tokens."""
    if not value:
        return []
    return [part.strip().lower() for part in value.split("+") if part.strip()]


def _build_hit(raw_name: str, row: DrugSaltCatalog, method: str, score: float) -> NormalizedDrug:
    return NormalizedDrug(
        query_name=raw_name,
        matched_brand=row.brand_name,
        generic_salt=row.generic_salt,
        salt_components=split_components(row.generic_salt),
        drug_class=row.drug_class,
        class_components=split_components(row.drug_class),
        therapeutic_area=row.therapeutic_area,
        allergy_group=row.allergy_group.lower() if row.allergy_group else None,
        is_chronic_common=bool(row.is_chronic_common),
        is_unknown_salt=False,
        match_method=method,
        match_score=round(score, 3),
    )


def normalize_drug_name(db: Session, raw_name: str) -> NormalizedDrug:
    """
    Matches a prescription brand or generic name against `drug_salt_catalog`
    using a strict multi-stage pipeline (exact -> direct salt -> stem prefix -> fuzzy).
    """
    if not raw_name or not raw_name.strip():
        return NormalizedDrug(query_name=raw_name or "")

    cleaned = clean_brand_text(raw_name)
    stem = _strip_strength_and_forms(cleaned)
    catalog = db.query(DrugSaltCatalog).all()

    if not catalog:
        return NormalizedDrug(query_name=raw_name)

    # 1. Exact normalized match
    for row in catalog:
        if row.brand_normalized == cleaned:
            return _build_hit(raw_name, row, "exact", 1.0)

    # 2. Direct generic salt mention (e.g., "Metformin Hydrochloride 500mg")
    #    Only match single-salt catalog rows first so plain salt doesn't collapse into a combo!
    single_salt_rows = [r for r in catalog if "+" not in r.generic_salt]
    for row in single_salt_rows:
        salt_low = row.generic_salt.strip().lower()
        if len(salt_low) >= 5 and re.search(rf"\b{re.escape(salt_low)}\b", cleaned):
            return _build_hit(raw_name, row, "salt_direct", 0.96)

    # 3. Exact core stem match (e.g., "Tab. Cetapin XR 500mg" -> "cetapin")
    if len(stem) >= 4:
        stem_matches: list[DrugSaltCatalog] = []
        for row in catalog:
            row_stem = _strip_strength_and_forms(row.brand_normalized)
            if row_stem == stem:
                stem_matches.append(row)
        if stem_matches:
            # Prefer exact token overlap on combo suffixes like "GP 1" vs plain brand
            best = max(
                stem_matches,
                key=lambda r: SequenceMatcher(None, cleaned, r.brand_normalized).ratio(),
            )
            return _build_hit(raw_name, best, "base_prefix", 0.92)

    # 4. Controlled fuzzy match (catches OCR typos like "Glycomt 500" -> "Glycomet 500")
    best_row: Optional[DrugSaltCatalog] = None
    best_score = 0.0
    for row in catalog:
        score_full = SequenceMatcher(None, cleaned, row.brand_normalized).ratio()
        row_stem = _strip_strength_and_forms(row.brand_normalized)
        # Only compare stems when both are meaningful length and share first letter
        score_stem = 0.0
        if len(stem) >= 4 and len(row_stem) >= 4 and stem[0] == row_stem[0]:
            score_stem = SequenceMatcher(None, stem, row_stem).ratio()
            # Penalize combo vs non-combo mismatches unless stem is nearly identical
            if ("gp" in row.brand_normalized.split()) != ("gp" in cleaned.split()):
                score_stem -= 0.12
            if ("av" in row.brand_normalized.split()) != ("av" in cleaned.split()):
                score_stem -= 0.12
            if ("am" in row.brand_normalized.split()) != ("am" in cleaned.split()):
                score_stem -= 0.12

        candidate_score = max(score_full, score_stem)
        if candidate_score > best_score:
            best_score = candidate_score
            best_row = row

    if best_row and best_score >= FUZZY_MATCH_THRESHOLD:
        return _build_hit(raw_name, best_row, "fuzzy", best_score)

    # 5. Safe fallback — explicitly mark unknown instead of hallucinating a salt!
    return NormalizedDrug(query_name=raw_name, is_unknown_salt=True, match_method="unmatched", match_score=best_score)
