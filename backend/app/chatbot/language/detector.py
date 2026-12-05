"""Local, fast multilingual language & script detector (en, hi, hi-Latn, mr, mr-Latn)."""

import re
from dataclasses import dataclass
from typing import Any, Literal

LanguageCode = Literal["en", "hi", "hi-Latn", "mr", "mr-Latn"]
ScriptCode = Literal["Latn", "Deva"]

_DEVANAGARI_LETTER_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_LETTER_RE = re.compile(r"[A-Za-z]")

_MARATHI_DEVA_MARKERS = {
    "आहे",
    "आहेत",
    "नाही",
    "कुठे",
    "कोठे",
    "किती",
    "उशीर",
    "उशिर",
    "उशिरा",
    "पोहोचेल",
    "पोचेल",
    "येईल",
    "सुटेल",
    "निघेल",
    "कधी",
    "गाडी",
    "गाड्या",
    "थांबते",
    "रद्द",
    "सांगा",
    "माहिती",
    "कोणत्या",
    "कोणता",
    "प्लॅटफॉर्म",
    "फलाट",
    "पासून",
    "पर्यंत",
    "उद्या",
    "काल",
    "परवा",
    "तुम्ही",
    "नमस्कार",
    "मदत",
    "तिकीट",
    "माझा",
    "तपासा",
    "खूप",
    "आभार",
    "निरोप",
    "पुन्हा",
    "भेटू",
    "करू",
    "शकता",
    "कसे",
    "कसा",
}

_HINDI_DEVA_MARKERS = {
    "है",
    "हैं",
    "नहीं",
    "कहाँ",
    "कहा",
    "किधर",
    "कितनी",
    "कितना",
    "कितने",
    "देर",
    "लेट",
    "पहुँचेगी",
    "पहुंचेगी",
    "आएगी",
    "छूटेगी",
    "निकलेगी",
    "कब",
    "गाड़ी",
    "रुकती",
    "रद्द",
    "बताओ",
    "बताइए",
    "कौन",
    "किस",
    "प्लेटफार्म",
    "प्लेटफॉर्म",
    "से",
    "तक",
    "कल",
    "परसों",
    "शुक्रिया",
    "धन्यवाद",
    "नमस्ते",
    "मदद",
    "क्या",
    "में",
    "पर",
    "बीच",
}

_MARATHI_LATN_MARKERS = {
    "kuthe",
    "kothe",
    "aahe",
    "ahe",
    "ahet",
    "kiti",
    "ushir",
    "ushira",
    "pohochel",
    "pochel",
    "kadhi",
    "udya",
    "gadi",
    "gadya",
    "sanga",
    "sutel",
    "nighe",
    "nighel",
    "kuthlya",
    "kontya",
    "pasun",
    "paryant",
    "thambte",
    "namaskar",
    "dhanyavad",
    "madat",
    "marathi",
    "falat",
    "maza",
    "kara",
    "tumhi",
    "kay",
    "karu",
    "shakta",
    "kase",
    "ahat",
    "khup",
    "abhar",
    "punha",
    "bhetu",
    "chala",
    "ka",
    "jhali",
}

_HINGLISH_MARKERS = {
    "kab",
    "kb",
    "kahan",
    "kaha",
    "kahaan",
    "kidhar",
    "kitni",
    "kitna",
    "kitne",
    "hai",
    "hain",
    "aaj",
    "kal",
    "parso",
    "pahunchegi",
    "pahuchegi",
    "pahochegi",
    "pahunch",
    "aayegi",
    "ayegi",
    "niklegi",
    "chhutegi",
    "chalti",
    "chal",
    "rahi",
    "kaun",
    "kaunsi",
    "konsi",
    "kis",
    "gaadi",
    "wahi",
    "woh",
    "se",
    "tak",
    "ke",
    "beech",
    "radd",
    "hua",
    "hui",
    "shukriya",
    "dhanyawad",
    "namaste",
    "batao",
    "bataiye",
    "kya",
    "mein",
    "par",
    "chahiye",
    "bhai",
    "mera",
    "karo",
    "madad",
    "kaise",
    "ho",
    "alvida",
    "koi",
    "sunao",
}

_ENGLISH_COMMON_WORDS = {
    "where",
    "is",
    "when",
    "will",
    "reach",
    "arrive",
    "depart",
    "from",
    "to",
    "at",
    "which",
    "platform",
    "how",
    "late",
    "trains",
    "between",
    "tomorrow",
    "today",
    "yesterday",
    "status",
    "cancelled",
    "schedule",
    "route",
    "the",
    "now",
    "please",
    "thanks",
    "hello",
    "help",
}


@dataclass
class LanguageDetectionResult:
    """Detailed language + script + code-mixing detection result."""

    language: LanguageCode
    script: ScriptCode
    confidence: float
    code_mixed: bool


def detect_explicit_language_request(text: str) -> LanguageCode | None:
    """Detect explicit user requests to switch reply language."""
    lower = text.lower()
    if re.search(r"\b(reply\s+in\s+hindi|speak\s+hindi|hindi\s+mein)\b", lower) or any(
        p in text for p in ("हिंदी में", "हिन्दी में")
    ):
        return "hi"
    if re.search(r"\b(reply\s+in\s+marathi|speak\s+marathi|marathi\s+madhe|marathit)\b", lower) or any(
        p in text for p in ("मराठीत", "मराठी मध्ये", "मराठीमध्ये")
    ):
        return "mr"
    if re.search(r"\b(reply\s+in\s+english|speak\s+english|in\s+english|english\s+mein)\b", lower):
        return "en"
    if re.search(r"\b(hinglish\s+mein|reply\s+in\s+hinglish)\b", lower):
        return "hi-Latn"
    return None


def detect_language_full(text: str, hint: str | None = None) -> LanguageDetectionResult:
    """Detect en, hi, hi-Latn, mr, or mr-Latn with script and code_mixed flag."""
    deva_chars = len(_DEVANAGARI_LETTER_RE.findall(text))
    latin_chars = len(_LATIN_LETTER_RE.findall(text))
    has_deva = deva_chars > 0
    has_latin = latin_chars > 0

    if has_deva:
        tokens = set(re.findall(r"[\u0900-\u097F]+", text))
        mr_score = len(tokens & _MARATHI_DEVA_MARKERS) * 2
        hi_score = len(tokens & _HINDI_DEVA_MARKERS) * 2

        # Marathi-specific char n-gram cues (ळ, ्या, ोहो, ाहे)
        if "ळ" in text:
            mr_score += 2
        if "ाहे" in text or "ोहो" in text or "्या" in text:
            mr_score += 1
        if "हैं" in text or "हाँ" in text or "ड़" in text or "ढ़" in text:
            hi_score += 1

        if mr_score > hi_score:
            lang: LanguageCode = "mr"
        elif hi_score > mr_score:
            lang = "hi"
        elif hint in ("mr", "hi"):
            lang = hint  # type: ignore[assignment]
        else:
            lang = "hi"

        conf = min(0.98, 0.78 + 0.05 * max(mr_score, hi_score))
        return LanguageDetectionResult(
            language=lang,
            script="Deva",
            confidence=round(conf, 2),
            code_mixed=has_latin,
        )

    # Latin script: distinguish mr-Latn, hi-Latn, and en
    latin_tokens = re.findall(r"[a-zA-Z]+", text.lower())
    token_set = set(latin_tokens)
    mr_latn_hits = len(token_set & _MARATHI_LATN_MARKERS)
    hi_latn_hits = len(token_set & _HINGLISH_MARKERS)
    en_hits = len(token_set & _ENGLISH_COMMON_WORDS)

    if mr_latn_hits >= 1 and mr_latn_hits >= hi_latn_hits:
        total = max(1, len(latin_tokens))
        ratio = mr_latn_hits / total
        conf = min(0.95, 0.72 + 0.15 * ratio + 0.05 * mr_latn_hits)
        return LanguageDetectionResult(
            language="mr-Latn",
            script="Latn",
            confidence=round(conf, 2),
            code_mixed=en_hits >= 1,
        )

    if hi_latn_hits >= 2 or (hi_latn_hits == 1 and len(latin_tokens) <= 6):
        total = max(1, len(latin_tokens))
        ratio = hi_latn_hits / total
        conf = min(0.95, 0.70 + 0.15 * ratio + 0.06 * hi_latn_hits)
        return LanguageDetectionResult(
            language="hi-Latn",
            script="Latn",
            confidence=round(conf, 2),
            code_mixed=en_hits >= 1,
        )

    if hint in ("en", "hi", "hi-Latn", "mr", "mr-Latn"):
        script: ScriptCode = "Deva" if hint in ("hi", "mr") else "Latn"
        return LanguageDetectionResult(
            language=hint,  # type: ignore[arg-type]
            script=script,
            confidence=0.75,
            code_mixed=False,
        )

    return LanguageDetectionResult(
        language="en",
        script="Latn",
        confidence=0.90,
        code_mixed=False,
    )


def detect_language(text: str, hint: str | None = None) -> tuple[str, float]:
    """Backward-compatible wrapper returning (language_code, confidence)."""
    res = detect_language_full(text, hint=hint)
    return res.language, res.confidence


def resolve_reply_language(
    raw_text: str,
    detected: LanguageDetectionResult,
    state: Any,
    language_hint: str | None = None,
) -> LanguageCode:
    """Apply explicit preference, explicit switch phrases, and 2-turn language stickiness."""
    explicit_req = detect_explicit_language_request(raw_text)
    if explicit_req is not None:
        state.preferred_language = explicit_req
        state.last_detected_language = explicit_req
        state.pending_switch_language = None
        state.pending_switch_count = 0
        return explicit_req

    if language_hint in ("en", "hi", "hi-Latn", "mr", "mr-Latn"):
        return language_hint  # type: ignore[return-value]

    if getattr(state, "preferred_language", None) in ("en", "hi", "hi-Latn", "mr", "mr-Latn"):
        return state.preferred_language

    prev_lang = getattr(state, "last_detected_language", None)
    if prev_lang is None:
        state.last_detected_language = detected.language
        return detected.language

    if detected.language == prev_lang:
        state.pending_switch_language = None
        state.pending_switch_count = 0
        return detected.language

    # Different language detected: require 2 consecutive turns before switching
    if getattr(state, "pending_switch_language", None) == detected.language:
        state.pending_switch_count = getattr(state, "pending_switch_count", 0) + 1
    else:
        state.pending_switch_language = detected.language
        state.pending_switch_count = 1

    if state.pending_switch_count >= 2:
        state.last_detected_language = detected.language
        state.pending_switch_language = None
        state.pending_switch_count = 0
        return detected.language

    return prev_lang
