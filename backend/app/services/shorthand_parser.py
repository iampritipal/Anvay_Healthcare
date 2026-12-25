"""
shorthand_parser.py — Deterministic parser for doctor prescription shorthand.

Converts codes like:
  - "1-0-1 AC"  -> morning_before_food, night_before_food
  - "0-0-1 HS"  -> night_bedtime
  - "OD PC"     -> morning_after_food
  - "BD"        -> morning_after_food, night_after_food
  - "TDS"       -> morning_after_food, afternoon_after_food, night_after_food
  - "SOS"       -> as_needed
"""

import re
from dataclasses import dataclass


@dataclass
class ParsedSchedule:
    schedule_buckets: list[str]
    plain_instructions: str
    is_parsed: bool


_TRIPLET_RE = re.compile(r"\b([0-2](?:\.5)?)\s*[-/]\s*([0-2](?:\.5)?)\s*[-/]\s*([0-2](?:\.5)?)\b")

_BUCKET_LABELS = {
    "morning_before_food": "Morning (before food)",
    "morning_after_food": "Morning (after food)",
    "afternoon_before_food": "Afternoon (before food)",
    "afternoon_after_food": "Afternoon (after food)",
    "night_before_food": "Night (before food)",
    "night_after_food": "Night (after food)",
    "night_bedtime": "Night (at bedtime)",
    "as_needed": "Only when needed (SOS)",
    "weekly": "Once a week (confirm day with doctor)",
    "unparsed": "Timing unclear — confirm with doctor",
}


def parse_frequency_shorthand(raw_frequency: str | None) -> ParsedSchedule:
    """Translates medical timing codes into plain-language daily schedule buckets."""
    if not raw_frequency or not raw_frequency.strip():
        return ParsedSchedule(
            schedule_buckets=["unparsed"],
            plain_instructions=_BUCKET_LABELS["unparsed"],
            is_parsed=False,
        )

    text = raw_frequency.strip()
    upper = text.upper()

    # Check food timing modifiers
    is_before_food = any(
        tok in upper
        for tok in [" AC", "A/C", "EMPTY STOMACH", "BEFORE FOOD", "BEFORE BREAKFAST", "BEFORE MEAL", "BBF"]
    ) or upper.startswith("AC ") or upper.endswith(" AC") or upper == "AC"
    is_bedtime = "HS" in re.findall(r"\b[A-Z]+\b", upper) or "BEDTIME" in upper or "AT NIGHT" in upper
    is_sos = "SOS" in re.findall(r"\b[A-Z]+\b", upper) or "WHEN NEEDED" in upper or "AS NEEDED" in upper
    is_weekly = "WEEKLY" in upper or "ONCE A WEEK" in upper or "QW" in re.findall(r"\b[A-Z]+\b", upper)

    if is_sos:
        return ParsedSchedule(
            schedule_buckets=["as_needed"],
            plain_instructions=_BUCKET_LABELS["as_needed"],
            is_parsed=True,
        )

    if is_weekly:
        return ParsedSchedule(
            schedule_buckets=["weekly"],
            plain_instructions=_BUCKET_LABELS["weekly"],
            is_parsed=True,
        )

    meal_suffix = "before_food" if is_before_food else "after_food"
    buckets: list[str] = []

    # 1. Triplet pattern like "1-0-1", "1-1-1", "0-0-1", "1/0/1"
    triplet = _TRIPLET_RE.search(upper)
    if triplet:
        m, a, n = triplet.group(1), triplet.group(2), triplet.group(3)
        parts: list[str] = []
        if float(m) > 0:
            buckets.append(f"morning_{meal_suffix}")
            parts.append(f"{m} in the Morning ({'before food' if is_before_food else 'after food'})")
        if float(a) > 0:
            buckets.append(f"afternoon_{meal_suffix}")
            parts.append(f"{a} in the Afternoon ({'before food' if is_before_food else 'after food'})")
        if float(n) > 0:
            bucket = "night_bedtime" if is_bedtime else f"night_{meal_suffix}"
            buckets.append(bucket)
            timing_label = "at bedtime" if is_bedtime else ("before food" if is_before_food else "after food")
            parts.append(f"{n} at Night ({timing_label})")

        if buckets:
            return ParsedSchedule(
                schedule_buckets=buckets,
                plain_instructions=", ".join(parts),
                is_parsed=True,
            )

    # 2. Classic Latin abbreviations (OD, BD/BID, TDS/TID, HS)
    words = set(re.findall(r"\b[A-Z]+\b", upper))
    if "TDS" in words or "TID" in words or "THRICE" in upper:
        buckets = [
            f"morning_{meal_suffix}",
            f"afternoon_{meal_suffix}",
            f"night_{meal_suffix}",
        ]
    elif "BD" in words or "BID" in words or "TWICE" in upper:
        buckets = [f"morning_{meal_suffix}", f"night_{meal_suffix}"]
    elif is_bedtime and ("OD" in words or len(words) <= 3):
        buckets = ["night_bedtime"]
    elif "OD" in words or "ONCE DAILY" in upper or "DAILY" in upper:
        buckets = [f"morning_{meal_suffix}"]

    if buckets:
        plain = ", ".join(_BUCKET_LABELS[b] for b in buckets)
        return ParsedSchedule(
            schedule_buckets=buckets,
            plain_instructions=plain,
            is_parsed=True,
        )

    return ParsedSchedule(
        schedule_buckets=["unparsed"],
        plain_instructions=f"As written: '{text}' — confirm timing with your doctor.",
        is_parsed=False,
    )
