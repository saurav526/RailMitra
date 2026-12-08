"""Unit tests for entity extraction, word boundaries, dates, PII, and Hinglish normalization."""

from datetime import date, datetime

from app.chatbot.language.detector import detect_language
from app.chatbot.language.transliteration import normalize_hinglish
from app.chatbot.nlu.entity_extractor import EntityCatalog, extract_date, extract_entities
from app.utils.pii import hash_pnr, scrub_pii
from app.utils.time_utils import IST


def _catalog() -> EntityCatalog:
    return EntityCatalog(
        trains_by_number={
            "12951": "Mumbai Rajdhani Express",
            "12627": "Karnataka Express",
            "12124": "Deccan Queen Express",
            "12009": "Mumbai Central Ahmedabad Shatabdi",
            "12007": "Chennai Central Mysuru Shatabdi",
        },
        train_aliases={
            "mumbai rajdhani": "12951",
            "deccan queen": "12124",
        },
        stations_by_code={
            "CSMT": "Chhatrapati Shivaji Maharaj Terminus",
            "PUNE": "Pune Junction",
            "NDLS": "New Delhi",
            "ST": "Surat",
        },
        station_aliases={
            "bombay": "CSMT",
            "vt": "CSMT",
            "cst": "CSMT",
            "poona": "PUNE",
            "pune": "PUNE",
            "nd": "NDLS",
            "new delhi": "NDLS",
            "delhi": "NDLS",
            "surat": "ST",
        },
    )


def test_word_boundary_prevents_false_station_matches() -> None:
    cat = _catalog()
    # "puneth" must NOT match "pune"; lowercase "st" in "first" must NOT match Surat (ST)
    ent = extract_entities("first puneth express", "first puneth express", cat)
    assert ent.at_station is None
    assert ent.from_station is None
    assert ent.to_station is None


def test_station_roles_and_aliases() -> None:
    cat = _catalog()
    ent = extract_entities(
        "Trains from poona to bombay tomorrow",
        "Trains from poona to bombay tomorrow",
        cat,
        ref_now=datetime(2026, 12, 3, 10, 0, tzinfo=IST),
    )
    assert ent.from_station == "PUNE"
    assert ent.to_station == "CSMT"
    assert ent.travel_date == date(2026, 12, 4)


def test_kal_tense_disambiguation() -> None:
    ref = datetime(2026, 12, 3, 10, 0, tzinfo=IST)
    d_past, _, amb_past = extract_date("12951 kal gayi thi", ref_now=ref)
    assert d_past == date(2026, 12, 2)
    assert amb_past is False

    d_future, _, amb_future = extract_date("12951 kal jayegi", ref_now=ref)
    assert d_future == date(2026, 12, 4)
    assert amb_future is False

    d_amb, _, amb = extract_date("12951 kal", ref_now=ref)
    assert d_amb is None
    assert amb is True


def test_fuzzy_train_typo_and_ambiguous_name() -> None:
    cat = _catalog()
    ent = extract_entities("mumbai rajdhni", "mumbai rajdhni", cat)
    assert ent.train_number == "12951"

    amb = extract_entities("where is shatabdi", "where is shatabdi", cat)
    assert amb.train_number is None
    assert len(amb.train_candidates) == 2


def test_pii_scrubber_preserves_5_digit_train_numbers() -> None:
    masked, data = scrub_pii("Check 12951 and PNR 1234567890 call +91 9876543210 email a@b.com")
    assert "12951" in masked
    assert "[PNR]" in masked
    assert "[PHONE]" in masked
    assert "[EMAIL]" in masked
    assert data["pnr"] == ["1234567890"]
    assert len(hash_pnr("1234567890")) == 12


def test_language_detection_and_transliteration() -> None:
    lang, _ = detect_language("Mumbai Rajdhani kitni late hai?")
    assert lang == "hi-Latn"
    assert normalize_hinglish("12951 kahan hai") == "12951 where is"
    assert normalize_hinglish("12951 kitni late hai") == "12951 how late hai"


def test_followup_pronoun_phrase_does_not_fuzzy_match_train_names() -> None:
    cat = _catalog()
    cat.trains_by_number["12615"] = "Grand Trunk Express"
    cat.trains_by_number["22225"] = "CSMT Solapur Vande Bharat Express"
    cat.trains_by_number["12859"] = "Gitanjali Express"

    ent = extract_entities("and when will it reach Surat?", "and when will it reach Surat?", cat)
    assert ent.to_station == "ST"
    assert ent.train_number is None
    assert ent.train_candidates == []

    ent_live = extract_entities("live status", "live status", cat)
    assert ent_live.train_number is None
    assert ent_live.train_candidates == []
