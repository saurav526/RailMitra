"""Multilingual NLU benchmark (160 queries), language stickiness, and Gemini fallback tests."""

import asyncio
import json
from pathlib import Path

import yaml

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.language.detector import detect_language_full, resolve_reply_language
from app.chatbot.language.transliteration import normalize_hinglish, prepare_for_classifier
from app.chatbot.llm.prompts import CLARIFICATION_CODE_TO_TEMPLATE, run_llm_nlu_fallback
from app.chatbot.nlu.entity_extractor import EntityCatalog, extract_date, extract_entities
from app.chatbot.nlu.intent_classifier import IntentClassifier

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURES_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "queries_multilingual.yaml"


def _load_catalog() -> EntityCatalog:
    with (REPO_ROOT / "data" / "nlu" / "station_aliases.json").open(encoding="utf-8-sig") as f:
        s_aliases = json.load(f)
    with (REPO_ROOT / "data" / "nlu" / "train_aliases.json").open(encoding="utf-8-sig") as f:
        t_aliases = json.load(f)

    return EntityCatalog(
        trains_by_number={
            "12951": "Mumbai Rajdhani Express",
            "12627": "Karnataka Express",
            "12124": "Deccan Queen Express",
            "12301": "Howrah New Delhi Rajdhani Express",
            "22225": "CSMT Solapur Vande Bharat Express",
        },
        train_aliases=t_aliases,
        stations_by_code={
            "CSMT": "Chhatrapati Shivaji Maharaj Terminus",
            "BCT": "Mumbai Central",
            "PUNE": "Pune Junction",
            "NDLS": "New Delhi",
            "ST": "Surat",
            "BRC": "Vadodara Junction",
            "BPL": "Bhopal Junction",
            "CNB": "Kanpur Central",
        },
        station_aliases=s_aliases,
    )


def test_multilingual_160_queries_benchmark() -> None:
    """Assert >=95% lang detect, >=88% intent/lang, >=95% train, >=90% station."""
    with FIXTURES_PATH.open(encoding="utf-8") as f:
        cases = yaml.safe_load(f)
    assert len(cases) >= 150

    clf = IntentClassifier()
    catalog = _load_catalog()

    lang_ok = 0
    intent_by_lang: dict[str, list[int]] = {}
    train_total = train_ok = 0
    stn_total = stn_ok = 0

    for item in cases:
        q = item["query"]
        exp_lang = item["language"]
        det = detect_language_full(q)
        if det.language == exp_lang:
            lang_ok += 1

        clf_text = prepare_for_classifier(q)
        pred = clf.predict(clf_text)
        intent_by_lang.setdefault(exp_lang, []).append(1 if pred.intent == item["intent"] else 0)

        norm = normalize_hinglish(q)
        ent = extract_entities(q, norm, catalog)

        if "train_number" in item:
            train_total += 1
            if ent.train_number == item["train_number"]:
                train_ok += 1

        for role_key, attr in (("station", "at_station"), ("from_station", "from_station"), ("to_station", "to_station")):
            if role_key in item:
                stn_total += 1
                got_codes = {ent.at_station, ent.from_station, ent.to_station}
                if getattr(ent, attr) == item[role_key] or (role_key == "station" and item[role_key] in got_codes):
                    stn_ok += 1

    lang_acc = lang_ok / len(cases)
    train_acc = train_ok / train_total
    stn_acc = stn_ok / stn_total

    assert lang_acc >= 0.95, f"Language detection accuracy {lang_acc:.3f} < 0.95"
    for lang, hits in intent_by_lang.items():
        acc = sum(hits) / len(hits)
        assert acc >= 0.88, f"Intent accuracy for {lang} is {acc:.3f} < 0.88"
    assert train_acc >= 0.95, f"Train extraction {train_acc:.3f} < 0.95"
    assert stn_acc >= 0.90, f"Station resolution {stn_acc:.3f} < 0.90"


def test_kal_devanagari_ambiguity_and_digits() -> None:
    d_amb, _, amb = extract_date("12951 कल")
    assert d_amb is None and amb is True
    d_fut, _, amb_f = extract_date("12951 कल जाएगी")
    assert d_fut is not None and amb_f is False
    d_mr_yday, _, amb_mr = extract_date("12951 काल आली")
    assert d_mr_yday is not None and amb_mr is False


def test_language_stickiness_and_explicit_switch() -> None:
    state = DialogueState(session_id="sticky-1")
    d1 = detect_language_full("12951 कहाँ है?")
    assert resolve_reply_language("12951 कहाँ है?", d1, state) == "hi"

    # Single English turn should stay sticky on 'hi'
    d2 = detect_language_full("Where is 12951?")
    assert resolve_reply_language("Where is 12951?", d2, state) == "hi"

    # 2nd consecutive English turn switches to 'en'
    d3 = detect_language_full("Where is 12627?")
    assert resolve_reply_language("Where is 12627?", d3, state) == "en"

    # Explicit Marathi switch overrides immediately
    d4 = detect_language_full("मराठीत सांगा")
    assert resolve_reply_language("मराठीत सांगा", d4, state) == "mr"


def test_gemini_multilingual_fallback_rejects_hallucination_and_maps_clarification() -> None:
    catalog = _load_catalog()

    class _FakeLLM:
        def is_configured(self) -> bool:
            return True

        async def generate(self, prompt: str) -> str:
            assert "Hindi" in prompt and "Marathi" in prompt
            return (
                '{"intent":"arrival_time","train_number":"12951",'
                '"from_station":"NONEXISTENT","to_station":"पुणे",'
                '"confidence":0.85,"needs_clarification":true,'
                '"clarification_code":"missing_station"}'
            )

    out = asyncio.run(run_llm_nlu_fallback("पुणे कब पहुंचेगी?", catalog, llm_client=_FakeLLM()))
    assert out is not None
    assert out.from_station is None  # hallucinated station rejected
    assert out.to_station == "PUNE"
    assert CLARIFICATION_CODE_TO_TEMPLATE[out.clarification_code] == "ask_station"  # type: ignore[index]
