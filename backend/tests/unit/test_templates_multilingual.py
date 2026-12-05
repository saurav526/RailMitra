"""Template key/placeholder parity and multilingual rendering tests."""

import re
from datetime import datetime
from pathlib import Path

import yaml

from app.chatbot.responses.builder import ResponseBuilder, delay_phrase, fmt_dt
from app.utils.time_utils import IST

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "app" / "chatbot" / "responses" / "templates"
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)")


def _load_yaml(name: str) -> dict[str, list[str]]:
    with (TEMPLATES_DIR / f"{name}.yaml").open(encoding="utf-8-sig") as f:
        raw = yaml.safe_load(f) or {}
    return {k: (v if isinstance(v, list) else [str(v)]) for k, v in raw.items()}


def test_template_key_and_placeholder_parity() -> None:
    en = _load_yaml("en")
    for stem in ("hi", "mr", "hi_latn"):
        other = _load_yaml(stem)
        missing = set(en.keys()) - set(other.keys())
        assert not missing, f"{stem}.yaml is missing keys: {sorted(missing)}"

        for key, variants in other.items():
            assert variants, f"{stem}.yaml key '{key}' has no variants"
            for v in variants:
                assert v.strip(), f"{stem}.yaml key '{key}' has empty variant"

        # Check Jinja variable names match en.yaml
        for key in en:
            en_vars = set(_PLACEHOLDER_RE.findall(" ".join(en[key])))
            other_vars = set(_PLACEHOLDER_RE.findall(" ".join(other[key])))
            # Allow delay_phrase/fmt_dt calls; verify any plain variable in other exists in en
            for var in other_vars:
                if var not in ("delay_phrase", "fmt_dt", "loop"):
                    assert var in en_vars, f"Unexpected placeholder '{var}' in {stem}.yaml:{key}"


def test_render_every_template_in_all_languages() -> None:
    builder = ResponseBuilder()
    now = datetime(2026, 12, 3, 19, 30, tzinfo=IST)
    sample_vars = {
        "train_no": "12951",
        "train_name": "मुंबई राजधानी",
        "delay_minutes": 15,
        "last_station": "वडोदरा",
        "next_station": "सूरत",
        "next_eta": now,
        "next_scheduled": now,
        "expected_platform": "1",
        "progress_percent": 45,
        "updated_min_ago": 2,
        "is_stale": False,
        "status": "running",
        "date_str": "04 Dec 2026",
        "weekdays": "Mon, Tue",
        "station_name": "पुणे",
        "station_code": "PUNE",
        "mode": "arrival",
        "expected_time": now,
        "scheduled_time": now,
        "platform": "2",
        "nearest_stops": "Surat (ST)",
        "trend": "recovering",
        "from_code": "PUNE",
        "to_code": "NDLS",
        "total_count": 1,
        "trains": [{"number": "12951", "name": "Rajdhani", "type": "Rajdhani", "departure": "5:00 PM", "arrival": "8:32 AM", "distance_km": 1384}],
        "total_stops": 7,
        "stops": [{"name": "Mumbai", "code": "BCT", "arr": "--", "dep": "5:00 PM", "day": 1}],
        "has_more": False,
        "candidates": [{"number": "12009", "name": "Shatabdi"}],
        "date_text": "कल",
    }

    en_keys = list(_load_yaml("en").keys())
    for lang in ("en", "hi", "mr", "hi-Latn"):
        for key in en_keys:
            out = builder.render(key, sample_vars, language=lang)
            assert out and "{{" not in out and "{%" not in out
            if lang in ("hi", "mr"):
                assert re.search(r"[\u0900-\u097F]", out), f"Expected Devanagari in {lang}:{key}: {out}"


def test_time_delay_and_missing_key_fallback(monkeypatch) -> None:
    evening = datetime(2026, 12, 3, 18, 15, tzinfo=IST)
    assert "शाम" in fmt_dt(evening, "hi")
    assert "संध्याकाळी" in fmt_dt(evening, "mr")
    assert "पहले" in delay_phrase(-5, "hi")
    assert "लवकर" in delay_phrase(-5, "mr")

    builder = ResponseBuilder()
    # Missing key falls back to English/key without crashing
    fallback_out = builder.render("greeting", {}, language="fr")
    assert "Hello!" in fallback_out or "Hi there!" in fallback_out

    monkeypatch.setenv("USE_DEVANAGARI_DIGITS", "true")
    from app.config import get_settings

    get_settings.cache_clear()
    out_deva = builder.render("train_not_found", {"train_no": "12951"}, language="hi")
    assert "१२९५१" in out_deva
    get_settings.cache_clear()
