"""Unit tests for IntentClassifier and 85-query fixture benchmark."""

from pathlib import Path

import yaml

from app.chatbot.language.transliteration import normalize_hinglish
from app.chatbot.nlu.entity_extractor import EntityCatalog, extract_entities
from app.chatbot.nlu.intent_classifier import IntentClassifier

FIXTURES_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "queries.yaml"


def _sample_catalog() -> EntityCatalog:
    return EntityCatalog(
        trains_by_number={
            "12951": "Mumbai Rajdhani Express",
            "12953": "August Kranti Rajdhani Express",
            "12124": "Deccan Queen Express",
            "12123": "Deccan Queen Express",
            "12627": "Karnataka Express",
            "12301": "Howrah New Delhi Rajdhani Express",
            "12009": "Mumbai Central Ahmedabad Shatabdi",
            "12263": "Pune Hazrat Nizamuddin Duronto",
            "22225": "CSMT Solapur Vande Bharat Express",
            "12801": "Purushottam Express",
        },
        train_aliases={
            "mumbai rajdhani": "12951",
            "august kranti": "12953",
            "deccan queen": "12124",
            "karnataka express": "12627",
        },
        stations_by_code={
            "CSMT": "Chhatrapati Shivaji Maharaj Terminus",
            "BCT": "Mumbai Central",
            "PUNE": "Pune Junction",
            "NDLS": "New Delhi",
            "ST": "Surat",
            "BPL": "Bhopal Junction",
            "CNB": "Kanpur Central",
            "HWH": "Howrah Junction",
            "JP": "Jaipur Junction",
            "SUR": "Solapur",
        },
        station_aliases={
            "mumbai": "CSMT",
            "mumbai central": "BCT",
            "pune": "PUNE",
            "new delhi": "NDLS",
            "delhi": "NDLS",
            "surat": "ST",
            "bhopal": "BPL",
            "kanpur": "CNB",
            "howrah": "HWH",
            "jaipur": "JP",
            "solapur": "SUR",
        },
    )


def test_fixture_85_queries_intent_and_entity_accuracy() -> None:
    """Assert >=90% intent accuracy and >=95% train_number extraction across 80+ queries."""
    with FIXTURES_PATH.open(encoding="utf-8") as f:
        cases = yaml.safe_load(f)

    assert len(cases) >= 80
    clf = IntentClassifier()
    catalog = _sample_catalog()

    intent_correct = 0
    train_total = 0
    train_correct = 0

    for item in cases:
        q = item["query"]
        norm = normalize_hinglish(q)
        pred = clf.predict(norm)
        if pred.intent == item["intent"]:
            intent_correct += 1

        if "train_number" in item:
            train_total += 1
            ent = extract_entities(q, norm, catalog)
            if ent.train_number == item["train_number"]:
                train_correct += 1

    intent_acc = intent_correct / len(cases)
    train_acc = train_correct / train_total if train_total else 1.0

    assert intent_acc >= 0.90, f"Intent accuracy {intent_acc:.3f} < 0.90"
    assert train_acc >= 0.95, f"Train extraction accuracy {train_acc:.3f} < 0.95"


def test_missing_model_artifact_falls_back_to_rules_only(tmp_path: Path) -> None:
    """Missing joblib artifact logs warning and uses rules without crashing."""
    clf = IntentClassifier(model_path=tmp_path / "does_not_exist.joblib")
    pred = clf.predict("where is 12951 now")
    assert pred.intent == "live_status"
    assert pred.source == "rules"
