"""Deterministic, zero-dependency emergency & safety detection and response builder."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from app.chatbot.language.detector import detect_language
from app.chatbot.language.transliteration import devanagari_to_ascii_digits
from app.config import get_settings
from app.schemas.chat import ChatReply, QuickReply
from app.utils.logger import get_logger

logger = get_logger(__name__)

_LEXICON_PATH = Path(__file__).resolve().parent / "lexicon.yaml"
_EMERGENCY_COUNTER: Counter[str] = Counter()


def _find_contacts_path() -> Path:
    candidates = [
        Path("/config/emergency_contacts.yaml"),
        Path(__file__).resolve().parents[4] / "config" / "emergency_contacts.yaml",
        Path(__file__).resolve().parents[3] / "config" / "emergency_contacts.yaml",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[1]


@dataclass
class EmergencyDetectionResult:
    """Result of deterministic emergency & safety detection."""

    is_emergency: bool
    category: str | None = None
    matched_term: str | None = None
    is_informational: bool = False


def _load_lexicon() -> tuple[list[re.Pattern[str]], dict[str, list[re.Pattern[str]]]]:
    with _LEXICON_PATH.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    excl = [re.compile(p, re.IGNORECASE) for p in raw.get("informational_exclusions", [])]
    cats: dict[str, list[re.Pattern[str]]] = {}
    for cat_name, cat_data in (raw.get("categories") or {}).items():
        cats[cat_name] = [re.compile(p, re.IGNORECASE) for p in cat_data.get("patterns", [])]
    return excl, cats


_INFO_EXCLUSIONS, _CATEGORY_PATTERNS = _load_lexicon()


def load_emergency_contacts() -> dict[str, Any]:
    """Load emergency contacts from config/emergency_contacts.yaml."""
    path = _find_contacts_path()
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def check_emergency_contacts_freshness() -> bool:
    """Warn at startup in production if emergency contacts were verified >90 days ago."""
    settings = get_settings()
    try:
        data = load_emergency_contacts()
        last_verified_str = str(data.get("last_verified", ""))
        review_days = int(data.get("review_after_days", 90))
        verified_date = date.fromisoformat(last_verified_str)
        age_days = (date.today() - verified_date).days
        if age_days > review_days:
            if settings.APP_ENV == "production":
                logger.warning(
                    "Emergency contacts last_verified=%s is %d days old (> %d days)",
                    last_verified_str,
                    age_days,
                    review_days,
                )
            return False
        return True
    except Exception as exc:
        logger.warning("Failed to check emergency contacts freshness: %s", exc)
        return False


def increment_emergency_metric(category: str | None) -> None:
    """Increment the emergency_triggers_total counter."""
    _EMERGENCY_COUNTER[category or "panic"] += 1


def get_emergency_metrics_snapshot() -> dict[str, Any]:
    """Return emergency trigger counts by category for /api/v1/metrics."""
    return {
        "emergency_triggers_total": sum(_EMERGENCY_COUNTER.values()),
        "emergency_by_category": dict(_EMERGENCY_COUNTER),
    }


def detect_emergency(text: str) -> EmergencyDetectionResult:
    """Detect urgent emergency/safety situations deterministically before NLU/rate-limit."""
    cleaned = devanagari_to_ascii_digits((text or "").strip())
    if not cleaned:
        return EmergencyDetectionResult(is_emergency=False)

    # Informational questions about rules/fines/helplines go to KB (Feature F)
    for pat in _INFO_EXCLUSIONS:
        if pat.search(cleaned):
            return EmergencyDetectionResult(is_emergency=False, is_informational=True)

    # Check high-specificity categories first, general panic last
    ordered_cats = [
        "medical",
        "fire",
        "accident",
        "harassment",
        "theft",
        "missing_child",
        "threat",
        "unsafe_night",
        "panic",
    ]
    for cat in ordered_cats:
        for pat in _CATEGORY_PATTERNS.get(cat, []):
            m = pat.search(cleaned)
            if m:
                return EmergencyDetectionResult(
                    is_emergency=True,
                    category=cat,
                    matched_term=m.group(0),
                )

    return EmergencyDetectionResult(is_emergency=False)


def _pick_reply_lang(raw_text: str, language_hint: str | None = None) -> str:
    if language_hint in ("en", "hi", "hi-Latn", "mr"):
        return language_hint
    det_lang, _ = detect_language(raw_text)
    if det_lang in ("mr", "mr-Latn"):
        return "mr"
    if det_lang in ("hi", "hi-Latn"):
        return det_lang
    return "en"


def build_responder_context_block(
    lang: str,
    train_no: str,
    train_name: str | None = None,
    last_station: str | None = None,
    next_station: str | None = None,
    next_eta: datetime | None = None,
    data_age_seconds: int | None = None,
    coach_seat: str | None = None,
    is_mock: bool = False,
) -> str:
    """Build a copyable plain-text context block for emergency responders (no LLM)."""
    eta_str = next_eta.strftime("%I:%M %p IST") if next_eta else "N/A"
    age_min = max(0, (data_age_seconds or 0) // 60)
    demo_note = " [DEMO DATA, not real train positions]" if is_mock else ""
    extra_cs = f"\nCoach/Seat: {coach_seat}" if coach_seat else ""
    if lang == "hi":
        return (
            f"\n\nभेजने के लिए संदेश (अनुमानित स्थिति, {age_min} मिनट पुराना){demo_note}:\n"
            f"ट्रेन: {train_no} {train_name or ''} | अंतिम स्टेशन: {last_station or 'अज्ञात'} | "
            f"अगला स्टेशन: {next_station or 'अज्ञात'} (अनुमानित समय: {eta_str}){extra_cs}"
        )
    if lang == "mr":
        return (
            f"\n\nपाठवण्यासाठी संदेश (अंदाजे स्थान, {age_min} मिनिटे जुना){demo_note}:\n"
            f"गाडी: {train_no} {train_name or ''} | शेवटचे स्थानक: {last_station or 'अज्ञात'} | "
            f"पुढील स्थानक: {next_station or 'अज्ञात'} (अंदाजे वेळ: {eta_str}){extra_cs}"
        )
    return (
        f"\n\nCopyable message for responders (approx. position, updated {age_min}m ago){demo_note}:\n"
        f"Train: {train_no} {train_name or ''} | Last crossed: {last_station or 'Unknown'} | "
        f"Next stop: {next_station or 'Unknown'} (approx. ETA {eta_str}){extra_cs}"
    )


def build_emergency_reply(
    raw_text: str,
    session_id: str,
    category: str | None,
    language_hint: str | None = None,
    responder_context: str = "",
) -> ChatReply:
    """Build the 4-part emergency response with helplines in the very first line."""
    lang = _pick_reply_lang(raw_text, language_hint=language_hint)
    contacts_cfg = load_emergency_contacts().get("contacts", {})
    n_rail = contacts_cfg.get("railway_helpline", {}).get("number", "139")
    n_rpf = contacts_cfg.get("rpf_security", {}).get("number", "182")
    n_nat = contacts_cfg.get("national_emergency", {}).get("number", "112")
    url_rm = contacts_cfg.get("rail_madad", {}).get(
        "url", "https://railmadad.indianrailways.gov.in"
    )

    if lang == "hi":
        text = (
            f"तुरंत कॉल करें: {n_rail} (रेलवे हेल्पलाइन - मेडिकल/सुरक्षा के लिए 1 दबाएं), "
            f"{n_rpf} (RPF सुरक्षा), {n_nat} (पुलिस/एम्बुलेंस), या {url_rm}\n"
            "ट्रेन में मौजूद TTE, गार्ड, RPF/GRP स्टाफ और आस-पास के यात्रियों को तुरंत बताएं।\n"
            "अपना ट्रेन नंबर, कोच और सीट भेजें — मैं भेजने के लिए तैयार संदेश बना दूंगा। "
            "(यह केवल आधिकारिक हेल्पलाइन की जानकारी है, सहायता अपने आप नहीं भेजी जाती।)"
            f"{responder_context}"
        )
        not_emerg = QuickReply(label="आपातकाल नहीं है? यहाँ टैप करें", payload="help")
    elif lang == "hi-Latn":
        text = (
            f"Turant call karein: {n_rail} (Railway Helpline - medical/security ke liye 1 dabayein), "
            f"{n_rpf} (RPF Security), {n_nat} (Police/Ambulance), ya {url_rm}\n"
            "Train mein maujood TTE, guard, RPF/GRP staff aur aas-paas ke passengers ko turant batayein.\n"
            "Apna train number, coach aur seat batayein — main bhejne ke liye message taiyar kar dunga. "
            "(Yeh sirf official helpline jaankari hai, madad apne aap nahi bheji jaati.)"
            f"{responder_context}"
        )
        not_emerg = QuickReply(label="Emergency nahi hai? Yahan tap karein", payload="help")
    elif lang == "mr":
        text = (
            f"तातडीने कॉल करा: {n_rail} (रेल्वे हेल्पलाईन - वैद्यकीय/सुरक्षेसाठी 1 दाबा), "
            f"{n_rpf} (RPF सुरक्षा), {n_nat} (पोलीस/रुग्णवाहिका), किंवा {url_rm}\n"
            "गाडीतील TTE, गार्ड, RPF/GRP कर्मचारी आणि जवळच्या प्रवाशांना लगेच कळवा.\n"
            "तुमचा गाडी क्रमांक, कोच आणि सीट पाठवा — मी पाठवण्यासाठी संदेश तयार करून देईन. "
            "(ही फक्त अधिकृत हेल्पलाईनची माहिती आहे, मदत आपोआप पाठवली जात नाही.)"
            f"{responder_context}"
        )
        not_emerg = QuickReply(label="आणीबाणी नाही का? येथे टॅप करा", payload="help")
    else:
        text = (
            f"Call immediately: {n_rail} (Railway Helpline - press 1 for medical/security), "
            f"{n_rpf} (RPF Security), {n_nat} (Police/Ambulance), or {url_rm}\n"
            "Alert onboard TTE, guard, RPF/GRP personnel, and passengers nearby right away.\n"
            "Share your train number, coach, and seat and I'll prepare a message you can send. "
            "(This points you to official channels and does not dispatch help automatically.)"
            f"{responder_context}"
        )
        not_emerg = QuickReply(label="Not an emergency? Tap here", payload="help")

    return ChatReply(
        text=text,
        quick_replies=[not_emerg],
        card=None,
        session_id=session_id,
        intent=f"emergency:{category or 'panic'}",
        confidence=1.0,
        language=lang,
        script="Deva" if lang in ("hi", "mr") else "Latn",
        code_mixed=False,
        data_age_seconds=None,
    )
