"""
pii_scrubber.py — Deterministic PII Masking Layer before external AI calls.

Why Microsoft interviewers love this:
Healthcare documents contain sensitive personal identifiers (phone numbers,
emails, Aadhaar-like IDs, explicit patient name/address labels). Before sending
text to an external LLM API, we mask those fields deterministically using regex
and keep a summary count of what was redacted.
"""

import re
from dataclasses import dataclass, field


@dataclass
class ScrubResult:
    scrubbed_text: str
    redactions: dict[str, int] = field(default_factory=dict)

    @property
    def total_redacted(self) -> int:
        return sum(self.redactions.values())


# Compiled regex patterns (fast and readable)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+91[\s-]?)?(?<!\d)[6-9]\d{4}[\s-]?\d{5}(?!\d)|\+\d{1,3}[\s-]?\d{6,14}")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}(?!\d)")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_LABELED_NAME_RE = re.compile(
    r"(?im)^(\s*(?:patient\s*name|name\s*of\s*patient|address|residential\s*address|guardian|s/o|d/o|w/o)\s*[:\-]\s*)(.+)$"
)


def scrub_pii(text: str) -> ScrubResult:
    """Masks sensitive personal identifiers in text and returns counts."""
    if not text:
        return ScrubResult(scrubbed_text="", redactions={})

    redactions: dict[str, int] = {}
    cleaned = text

    def _apply(pattern: re.Pattern, replacement: str, label: str, src: str) -> str:
        updated, count = pattern.subn(replacement, src)
        if count:
            redactions[label] = redactions.get(label, 0) + count
        return updated

    # Order matters: Aadhaar/Email/Labeled lines first, then phones & PAN
    cleaned = _apply(_EMAIL_RE, "[REDACTED_EMAIL]", "email", cleaned)
    cleaned = _apply(_AADHAAR_RE, "[REDACTED_ID]", "gov_id", cleaned)
    cleaned = _apply(_PAN_RE, "[REDACTED_PAN]", "pan_id", cleaned)
    cleaned = _apply(_PHONE_RE, "[REDACTED_PHONE]", "phone", cleaned)

    def _mask_label(match: re.Match) -> str:
        redactions["labeled_pii"] = redactions.get("labeled_pii", 0) + 1
        return f"{match.group(1)}[REDACTED]"

    cleaned = _LABELED_NAME_RE.sub(_mask_label, cleaned)

    return ScrubResult(scrubbed_text=cleaned, redactions=redactions)
