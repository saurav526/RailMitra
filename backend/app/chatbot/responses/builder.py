"""Sandboxed Jinja2 multilingual YAML response template renderer."""

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from jinja2.sandbox import SandboxedEnvironment

from app.config import get_settings
from app.utils.logger import get_logger
from app.utils.time_utils import IST, now_ist

logger = get_logger(__name__)
_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
_ASCII_TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")


def _to_locale_digits(text: str, lang: str) -> str:
    if lang in ("hi", "mr") and get_settings().USE_DEVANAGARI_DIGITS:
        return text.translate(_ASCII_TO_DEVA)
    return text


def delay_phrase(delay_minutes: int | None, lang: str = "en") -> str:
    """Format delay integer into natural localized phrasing."""
    if lang == "hi":
        if delay_minutes is None or delay_minutes == 0:
            return "समय पर चल रही है"
        if delay_minutes < 0:
            return f"{abs(delay_minutes)} मिनट पहले चल रही है"
        return f"{delay_minutes} मिनट लेट चल रही है"
    if lang == "mr":
        if delay_minutes is None or delay_minutes == 0:
            return "वेळेवर धावत आहे"
        if delay_minutes < 0:
            return f"{abs(delay_minutes)} मिनिटे लवकर धावत आहे"
        return f"{delay_minutes} मिनिटे उशिराने धावत आहे"
    if lang == "hi-Latn":
        if delay_minutes is None or delay_minutes == 0:
            return "time par chal rahi hai"
        if delay_minutes < 0:
            return f"{abs(delay_minutes)} min pehle chal rahi hai"
        return f"{delay_minutes} min late chal rahi hai"
    if lang == "mr-Latn":
        if delay_minutes is None or delay_minutes == 0:
            return "velevar dhavat ahe"
        if delay_minutes < 0:
            return f"{abs(delay_minutes)} min lavkar dhavat ahe"
        return f"{delay_minutes} min ushirane dhavat ahe"

    if delay_minutes is None or delay_minutes == 0:
        return "running on time"
    if delay_minutes < 0:
        return f"running {abs(delay_minutes)} min early"
    return f"running {delay_minutes} min late"


def _time_of_day_hi(hour: int) -> str:
    if 4 <= hour < 12:
        return "सुबह"
    if 12 <= hour < 16:
        return "दोपहर"
    if 16 <= hour < 20:
        return "शाम"
    return "रात"


def _time_of_day_mr(hour: int) -> str:
    if 4 <= hour < 12:
        return "सकाळी"
    if 12 <= hour < 16:
        return "दुपारी"
    if 16 <= hour < 20:
        return "संध्याकाळी"
    return "रात्री"


def fmt_dt(dt: datetime | None, lang: str = "en") -> str:
    """Format an IST datetime in locale-appropriate 12-hour format."""
    if dt is None:
        return "--"
    local = dt.astimezone(IST)
    today = now_ist().date()
    diff = (local.date() - today).days
    hour12 = local.strftime("%I:%M").lstrip("0")

    if lang == "hi":
        tod = _time_of_day_hi(local.hour)
        base = f"{tod} {hour12}"
        if diff == 1:
            return f"कल {base}"
        if diff == -1:
            return f"बीते कल {base}"
        if diff != 0:
            return f"{local.strftime('%d %b')} {base}"
        return base

    if lang == "mr":
        tod = _time_of_day_mr(local.hour)
        base = f"{tod} {hour12}"
        if diff == 1:
            return f"उद्या {base}"
        if diff == -1:
            return f"काल {base}"
        if diff != 0:
            return f"{local.strftime('%d %b')} {base}"
        return base

    time_str = local.strftime("%I:%M %p").lstrip("0")
    if diff == 1:
        return f"{'kal' if lang == 'hi-Latn' else ('udya' if lang == 'mr-Latn' else 'tomorrow at')} {time_str}"
    if diff == -1:
        return f"{'yesterday at' if lang == 'en' else 'kal'} {time_str}"
    if diff != 0:
        return f"{local.strftime('%d %b')} at {time_str}"
    return time_str


def _lang_to_file_stem(lang: str) -> str:
    mapping = {
        "en": "en",
        "hi": "hi",
        "hi-Latn": "hi_latn",
        "mr": "mr",
        "mr-Latn": "mr_latn",
    }
    return mapping.get(lang, "en")


class ResponseBuilder:
    """Loads per-language YAML templates and renders them safely with Jinja2."""

    def __init__(self, templates_dir: Path | None = None) -> None:
        self._dir = templates_dir or _TEMPLATES_DIR
        self._env = SandboxedEnvironment(autoescape=False, trim_blocks=True, lstrip_blocks=True)
        self._env.globals["delay_phrase"] = delay_phrase
        self._env.globals["fmt_dt"] = fmt_dt
        self._templates: dict[str, dict[str, list[str]]] = {}

    def _load_stem(self, stem: str) -> dict[str, list[str]]:
        if stem not in self._templates:
            path = self._dir / f"{stem}.yaml"
            if not path.exists():
                path = self._dir / "en.yaml"
            with path.open(encoding="utf-8-sig") as f:
                raw = yaml.safe_load(f) or {}
            self._templates[stem] = {
                k: (v if isinstance(v, list) else [str(v)]) for k, v in raw.items()
            }
        return self._templates[stem]

    def render(
        self,
        key: str,
        variables: dict[str, Any] | None = None,
        language: str = "en",
        variant_seed: str = "",
    ) -> str:
        """Render a template key in the target language, falling back safely to English."""
        stem = _lang_to_file_stem(language)
        lang_pack = self._load_stem(stem)
        variants = lang_pack.get(key)

        if not variants and stem == "mr_latn":
            variants = self._load_stem("mr").get(key)

        if not variants:
            if stem != "en":
                logger.warning("Missing template key '%s' in '%s.yaml'; falling back to en.yaml", key, stem)
            variants = self._load_stem("en").get(key) or [key]

        if len(variants) == 1:
            chosen = variants[0]
        else:
            idx = int(hashlib.sha256(variant_seed.encode("utf-8")).hexdigest(), 16) % len(variants)
            chosen = variants[idx]

        rendered = self._env.from_string(chosen).render(**(variables or {}))
        cleaned = " ".join(line.strip() for line in rendered.strip().splitlines() if line.strip())
        return _to_locale_digits(cleaned, language)


_builder: ResponseBuilder | None = None


def get_response_builder() -> ResponseBuilder:
    """Return the shared ResponseBuilder singleton."""
    global _builder
    if _builder is None:
        _builder = ResponseBuilder()
    return _builder
