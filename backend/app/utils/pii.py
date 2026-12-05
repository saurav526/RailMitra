"""PII detection and masking for chat logs and LLM prompts."""

import hashlib
import re

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b|\b\d{12}\b")
_PNR_CONTEXT_RE = re.compile(r"\b(?:pnr|status\s+of\s+pnr|ticket)\s*(?:no\.?|number|is|:|#)?\s*(\d{10})\b", re.I)
_INTL_PHONE_RE = re.compile(r"(?:\+91[\s-]?|0)([6-9]\d{9})\b")
_TEN_DIGIT_RE = re.compile(r"\b(\d{10})\b")


def hash_pnr(pnr: str) -> str:
    """Return a short non-reversible SHA-256 hash of a PNR for safe logging."""
    return hashlib.sha256(pnr.strip().encode("utf-8")).hexdigest()[:12]


def scrub_pii(text: str) -> tuple[str, dict[str, list[str]]]:
    """Mask emails, Aadhaar-like 12-digit numbers, phones, and 10-digit PNRs.

    5-digit train numbers are never masked.
    10-digit numbers in PNR context (or non-[6-9] leading digits) are extracted
    into `extracted['pnr']` for the PNR handler only and replaced with `[PNR]`.
    """
    extracted: dict[str, list[str]] = {"pnr": [], "phone": [], "email": [], "aadhaar": []}
    masked = text

    # 1. Emails
    def _mask_email(m: re.Match[str]) -> str:
        extracted["email"].append(m.group(0))
        return "[EMAIL]"

    masked = _EMAIL_RE.sub(_mask_email, masked)

    # 2. Aadhaar-like 12-digit numbers (must run before 10-digit checks)
    def _mask_aadhaar(m: re.Match[str]) -> str:
        extracted["aadhaar"].append(m.group(0))
        return "[AADHAAR]"

    masked = _AADHAAR_RE.sub(_mask_aadhaar, masked)

    # 3. Explicit PNR context + 10 digits
    def _mask_pnr_ctx(m: re.Match[str]) -> str:
        pnr = m.group(1)
        extracted["pnr"].append(pnr)
        return m.group(0).replace(pnr, "[PNR]")

    masked = _PNR_CONTEXT_RE.sub(_mask_pnr_ctx, masked)

    # 4. +91 / 0 prefixed Indian mobile numbers
    def _mask_intl_phone(m: re.Match[str]) -> str:
        extracted["phone"].append(m.group(0))
        return "[PHONE]"

    masked = _INTL_PHONE_RE.sub(_mask_intl_phone, masked)

    # 5. Remaining bare 10-digit numbers
    def _mask_ten_digit(m: re.Match[str]) -> str:
        num = m.group(1)
        # If user typed a bare 10-digit number starting with 6-9 without "pnr" keyword,
        # treat as phone unless it looks like a standalone PNR query (handled below).
        if num[0] in "6789" and "pnr" not in text.lower():
            extracted["phone"].append(num)
            return "[PHONE]"
        extracted["pnr"].append(num)
        return "[PNR]"

    masked = _TEN_DIGIT_RE.sub(_mask_ten_digit, masked)
    return masked, extracted
