"""
red_flag_engine.py — Deterministic Emergency Red-Flag Symptom Guardrail.

Why pure Python rules instead of an LLM?
In a healthcare emergency (chest pain, breathlessness, stroke signs, severe low
blood sugar), an AI model must NEVER be trusted to decide whether a patient is
"probably fine." This rule-based engine runs FIRST on every symptom log and Q&A
message, supporting English, Hindi (Devanagari/Hinglish), and Gujarati keywords.
"""

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class RedFlagResult:
    is_red_flag: bool
    matched_rule: Optional[str] = None
    severity: str = "normal"  # "urgent" | "normal"
    guidance: str = ""
    emergency_numbers: list[str] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self.emergency_numbers is None:
            self.emergency_numbers = ["108", "112"] if self.is_red_flag else []


# Each rule: (rule_id, human_label, list_of_regex_patterns)
_RED_FLAG_RULES: list[tuple[str, str, list[str]]] = [
    (
        "cardiac_chest",
        "Possible Cardiac / Chest Emergency",
        [
            r"\bchest\s*(?:pain|tightness|pressure|heaviness|burning)\b",
            r"\bpain\s+in\s+(?:left\s+)?(?:chest|arm|jaw)\b",
            r"\bseene\s*me\s*dard\b",
            r"\bchhati\s*ma\s*dukha\w*\b",
            r"सीने\s*में\s*दर्द",
            r"છાતીમાં\s*દુખાવો",
            r"\bheart\s*attack\b",
        ],
    ),
    (
        "breathing_distress",
        "Severe Breathing Difficulty",
        [
            r"\b(?:shortness\s+of\s+breath|breathless\w*|difficulty\s+breathing|can'?t\s+breathe|trouble\s+breathing|gasping)\b",
            r"\bsaans\s*(?:lene\s*me\s*takleef|nahi\s*aa\s*rahi|phool\w*)\b",
            r"\bshwas\s*levama\s*taklif\b",
            r"सांस\s*लेने\s*में\s*तकलीफ",
            r"શ્વાસ\s*લેવામાં\s*તકલીફ",
        ],
    ),
    (
        "neuro_stroke",
        "Possible Stroke / Fainting Signs",
        [
            r"\b(?:faint\w*|passed\s+out|unconscious|slurred\s+speech|face\s+droop\w*|one[- ]sided\s+weakness|paralysis|seizure\w*|convulsion\w*)\b",
            r"\bbehosh\w*\b",
            r"\bchakkar\s+aa\s+ke\s+gir\w*\b",
            r"बेहोश",
            r"બેભાન",
        ],
    ),
    (
        "severe_bleeding",
        "Severe Bleeding",
        [
            r"\b(?:severe\s+bleeding|heavy\s+bleeding|vomiting\s+blood|coughing\s+up\s+blood|blood\s+in\s+stool|uncontrolled\s+bleeding)\b",
            r"\bkhoon\s+(?:ki\s+ulti|bah\s+raha)\b",
            r"खून\s*की\s*उल्टी",
        ],
    ),
    (
        "severe_hypoglycemia",
        "Possible Severe Low Blood Sugar",
        [
            r"\b(?:sugar|glucose)\s*(?:is\s*)?(?:below\s*70|[2-6]\d)\b",
            r"\blow\s+sugar\b.{0,25}\b(?:dizz\w*|sweat\w*|confus\w*|shak\w*|faint\w*)\b",
            r"\b(?:dizz\w*|sweat\w*|confus\w*)\b.{0,25}\blow\s+(?:blood\s+)?sugar\b",
        ],
    ),
    (
        "severe_allergic_reaction",
        "Possible Severe Allergic Reaction",
        [
            r"\b(?:throat\s+swelling|swollen\s+(?:lips|tongue|throat)|anaphylaxis|severe\s+allergic)\b",
        ],
    ),
]

_URGENT_GUIDANCE = {
    "en": (
        "These symptoms need immediate medical attention. Please call emergency services "
        "(108 / 112) or go to the nearest emergency room right away, and tap below to alert "
        "your family contact."
    ),
    "hi": (
        "इन लक्षणों के लिए तुरंत डॉक्टर या आपातकालीन मदद की जरूरत है। कृपया अभी 108 / 112 "
        "पर कॉल करें या नजदीकी अस्पताल के इमरजेंसी विभाग में जाएं और अपने परिवार को सूचित करें।"
    ),
    "gu": (
        "આ લક્ષણો માટે તાત્કાલિક તબીબી મદદ જરૂરી છે. કૃપા કરીને તરત જ 108 / 112 પર કૉલ કરો "
        "અથવા નજીકની હોસ્પિટલના ઇમરજન્સી વિભાગમાં જાઓ અને તમારા પરિવારને જાણ કરો."
    ),
}

_NORMAL_GUIDANCE = {
    "en": (
        "I have logged this symptom for your timeline and next doctor visit. Since I am not "
        "a doctor, please monitor how you feel and consult your doctor if it continues or gets worse."
    ),
    "hi": (
        "मैंने यह लक्षण आपके रिकॉर्ड और अगली डॉक्टर विज़िट के लिए दर्ज कर लिया है। चूँकि मैं डॉक्टर "
        "नहीं हूँ, कृपया ध्यान रखें और यदि यह जारी रहे या बढ़े तो अपने डॉक्टर से सलाह लें।"
    ),
    "gu": (
        "મેં આ લક્ષણ તમારી નોંધ અને આગામી ડૉક્ટરની મુલાકાત માટે સાચવી લીધું છે. હું ડૉક્ટર નથી, "
        "તેથી જો આ ચાલુ રહે અથવા વધે તો કૃપા કરીને તમારા ડૉક્ટરનો સંપર્ક કરો."
    ),
}


def check_red_flag_symptom(text: str, lang: str = "en") -> RedFlagResult:
    """Checks symptom text against deterministic emergency rules."""
    cleaned = (text or "").strip()
    target_lang = lang if lang in ("en", "hi", "gu") else "en"

    if not cleaned:
        return RedFlagResult(
            is_red_flag=False,
            matched_rule=None,
            severity="normal",
            guidance=_NORMAL_GUIDANCE[target_lang],
        )

    low = cleaned.lower()
    for rule_id, rule_label, patterns in _RED_FLAG_RULES:
        for pat in patterns:
            if re.search(pat, low, re.IGNORECASE):
                return RedFlagResult(
                    is_red_flag=True,
                    matched_rule=f"{rule_id}: {rule_label}",
                    severity="urgent",
                    guidance=_URGENT_GUIDANCE[target_lang],
                )

    return RedFlagResult(
        is_red_flag=False,
        matched_rule=None,
        severity="normal",
        guidance=_NORMAL_GUIDANCE[target_lang],
    )
