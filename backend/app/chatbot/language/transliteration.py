"""Devanagari digit/variant normalization and Hinglish/Marathi-to-English intent mapping."""

import re

_DEVA_DIGIT_TRANS = str.maketrans("०१२३४५६७८९", "0123456789")

_DEVA_SPELLING_VARIANTS: list[tuple[str, str]] = [
    ("गाड़ी", "गाडी"),
    ("पहुँचेगी", "पहुंचेगी"),
    ("पहुँच", "पहुंच"),
    ("कहाँ", "कहा"),
    ("हैं", "है"),
    ("नहीं", "नही"),
    ("ड़", "ड"),
    ("ढ़", "ढ"),
    ("क़", "क"),
    ("ख़", "ख"),
    ("ग़", "ग"),
    ("ज़", "ज"),
    ("फ़", "फ"),
]

_HINGLISH_CANONICAL: list[tuple[str, str]] = [
    (r"\bkahaan\b|\bkaha\b", "kahan"),
    (r"\bkitna\b|\bkitne\b", "kitni"),
    (r"\bpahuchegi\b|\bpahochegi\b|\bpohonchegi\b", "pahunchegi"),
    (r"\bayegi\b", "aayegi"),
    (r"\bkb\b", "kab"),
    (r"\bkuthe\b|\bkothe\b", "kuthe"),
    (r"\baahe\b", "ahe"),
]

_INTENT_PHRASE_MAP: list[tuple[str, str]] = [
    # Hinglish
    (r"\bkahan\s+hai\b", "where is"),
    (r"\bkidhar\s+hai\b", "where is"),
    (r"\bkitni\s+late\b|\bkitni\s+der\b", "how late"),
    (r"\bkaun\s*si\s+platform\b|\bkaun\s+se\s+platform\b|\bkis\s+platform\b", "which platform"),
    (r"\bke\s+beech\b", "between"),
    (r"\bwahi\s+train\b|\bwoh\s+train\b", "that train"),
    (r"\bcancel\s+hui\b|\bradd\s+hui\b", "cancelled"),
    (r"\bpahunchegi\b", "reach"),
    (r"\baayegi\b", "arrive"),
    (r"\bniklegi\b|\bchhutegi\b", "depart"),
    (r"\bkab\b", "when"),
    (r"\baaj\b", "today"),
    (r"\bparso\b", "day after tomorrow"),
    (r"\bgaadi\b|\bgadi\b", "train"),
    (r"\bshukriya\b|\bdhanyawad\b|\bdhanyavad\b", "thanks"),
    (r"\bnamaste\b|\bnamaskar\b", "hello"),
    # Roman Marathi
    (r"\bkuthe\s+ahe\b", "where is"),
    (r"\bkiti\s+ushir\b|\bushir\s+ahe\b", "how late"),
    (r"\bpohochel\b|\bpochel\b", "reach"),
    (r"\bkadhi\b", "when"),
    (r"\bsutel\b|\bnighel\b", "depart"),
    (r"\budya\b", "tomorrow"),
    (r"\bpasun\b", "from"),
    (r"\bparyant\b", "to"),
    (r"\bfalat\b|\bkontya\s+platform\b", "which platform"),
    # Devanagari Hindi & Marathi intent words -> English tokens
    (r"कहा\s+है|किधर\s+है|कुठे\s+आहे|कोठे\s+आहे", "where is"),
    (r"कितनी\s+लेट|कितना\s+लेट|कितनी\s+देर|किती\s+उशीर|किती\s+उशिर|उशिरा", "how late"),
    (r"पहुंचेगी|पोहोचेल|पोचेल|आएगी|येईल", "reach"),
    (r"छूटेगी|निकलेगी|सुटेल|निघेल", "depart"),
    (r"कब|कधी", "when"),
    (r"प्लेटफार्म|प्लेटफॉर्म|प्लॅटफॉर्म|फलाट", "which platform"),
    (r"रद्द|कॅन्सल", "cancelled"),
    (r"गाडी|ट्रेन", "train"),
    (r"से|पासून", "from"),
    (r"तक|पर्यंत", "to"),
    (r"आज", "today"),
    (r"उद्या", "tomorrow"),
    (r"परसों|परवा", "day after tomorrow"),
    (r"नमस्ते|नमस्कार", "hello"),
    (r"शुक्रिया|धन्यवाद", "thanks"),
    (r"मदद|मदत", "help"),
    (r"टाइम\s*टेबल|वेळापत्रक|शेड्यूल", "schedule"),
    (r"पीएनआर", "pnr"),
    (r"सीट|जागा|तिकीट", "seat availability"),
]


def devanagari_to_ascii_digits(text: str) -> str:
    """Convert Devanagari digits (०-९) to ASCII digits (0-9)."""
    return text.translate(_DEVA_DIGIT_TRANS)


def normalize_devanagari(text: str) -> str:
    """Normalize common Devanagari spelling, nukta, and anusvara variants."""
    out = devanagari_to_ascii_digits(text)
    for src, dst in _DEVA_SPELLING_VARIANTS:
        out = out.replace(src, dst)
    return out


def normalize_hinglish(text: str) -> str:
    """Normalize Devanagari digits/variants and map Hinglish/Hindi/Marathi intent words to English."""
    out = normalize_devanagari(text)
    for pattern, repl in _HINGLISH_CANONICAL:
        out = re.sub(pattern, repl, out, flags=re.IGNORECASE)
    for pattern, repl in _INTENT_PHRASE_MAP:
        out = re.sub(pattern, f" {repl} ", out, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", out).strip()


def prepare_for_classifier(text: str) -> str:
    """Concatenate normalized original text with canonical English intent tokens."""
    orig = normalize_devanagari(text)
    mapped = normalize_hinglish(text)
    if orig.lower() == mapped.lower():
        return mapped
    return f"{orig} {mapped}".strip()
