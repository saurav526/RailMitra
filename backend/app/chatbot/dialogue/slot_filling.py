"""Slot requirements, follow-up resolution, and disambiguation logic."""

import re
from dataclasses import dataclass

from app.chatbot.dialogue.state_manager import CandidateOption, DialogueState
from app.chatbot.nlu.entity_extractor import ExtractedEntities

REQUIRED_SLOTS: dict[str, list[str]] = {
    "live_status": ["train"],
    "delay_info": ["train"],
    "cancellations": ["train"],
    "train_schedule": ["train"],
    "arrival_time": ["train", "station"],
    "departure_time": ["train", "station"],
    "platform_info": ["train", "station"],
    "trains_between": ["from_station", "to_station"],
}

_ORDINAL_MAP = {
    "1": 0,
    "first": 0,
    "the first one": 0,
    "1st": 0,
    "2": 1,
    "second": 1,
    "the second one": 1,
    "2nd": 1,
    "3": 2,
    "third": 2,
    "the third one": 2,
    "3rd": 2,
}

_FOLLOWUP_TRAIN_RE = re.compile(r"\b(it|that\s+train|this\s+train|wahi\s+train|same\s+train)\b", re.I)
_CORRECTION_RE = re.compile(r"\b(no|actually|sorry|i\s+meant|change\s+to)\b", re.I)


@dataclass
class SlotDecision:
    """Result of slot resolution: either ready to handle, or ask a clarification question."""

    ready: bool
    intent: str
    entities: ExtractedEntities
    ask_template_key: str | None = None
    ask_vars: dict[str, object] | None = None
    quick_replies: list[tuple[str, str]] | None = None


def try_resolve_disambiguation(
    text: str, state: DialogueState, entities: ExtractedEntities
) -> str | None:
    """If pending_candidates exist, resolve user choice by ordinal, number, or name."""
    if not state.pending_candidates:
        return None
    cleaned = text.strip().lower()
    if cleaned in _ORDINAL_MAP:
        idx = _ORDINAL_MAP[cleaned]
        if idx < len(state.pending_candidates):
            return state.pending_candidates[idx].key

    if entities.train_number:
        return entities.train_number

    for cand in state.pending_candidates:
        if cand.key.lower() == cleaned or cleaned in cand.label.lower():
            return cand.key
    return None


def resolve_slots(
    text: str,
    intent: str,
    entities: ExtractedEntities,
    state: DialogueState,
) -> SlotDecision:
    """Merge extracted entities with dialogue state and check required slots."""
    active_intent = intent

    # 1. Handle disambiguation reply
    chosen_key = try_resolve_disambiguation(text, state, entities)
    if chosen_key is not None:
        entities.train_number = chosen_key
        state.pending_candidates = []
        state.pending_slot = None
        if state.last_intent and state.last_intent in REQUIRED_SLOTS:
            active_intent = state.last_intent

    # 2. Handle pending slot reply without re-classifying
    elif state.pending_slot and state.last_intent:
        if state.pending_slot == "train" and (entities.train_number or entities.train_candidates):
            active_intent = state.last_intent
            state.pending_slot = None
        elif state.pending_slot == "station" and (
            entities.at_station or entities.to_station or entities.from_station
        ):
            active_intent = state.last_intent
            state.pending_slot = None
        elif state.pending_slot == "from_station" and (
            entities.from_station or entities.at_station
        ):
            if not entities.from_station:
                entities.from_station = entities.at_station
            active_intent = state.last_intent
            state.pending_slot = None
        elif state.pending_slot == "to_station" and (entities.to_station or entities.at_station):
            if not entities.to_station:
                entities.to_station = entities.at_station
            active_intent = state.last_intent
            state.pending_slot = None
        elif state.pending_slot == "date" and entities.travel_date is not None:
            active_intent = state.last_intent
            state.pending_slot = None

    # 3. Handle correction ("no, I meant 12627") or date-only follow-up ("what about tomorrow?")
    if (
        entities.train_number
        and _CORRECTION_RE.search(text)
        and state.last_intent in REQUIRED_SLOTS
        and intent == "out_of_scope"
    ):
        active_intent = state.last_intent

    if (
        entities.travel_date is not None
        and entities.train_number is None
        and entities.from_station is None
        and entities.to_station is None
        and entities.at_station is None
        and state.last_intent in REQUIRED_SLOTS
    ):
        active_intent = state.last_intent

    # 4. Context switch vs follow-up memory
    if entities.train_number is None and not entities.train_candidates:
        if active_intent in REQUIRED_SLOTS and "train" in REQUIRED_SLOTS[active_intent]:
            if _FOLLOWUP_TRAIN_RE.search(text) or state.last_train:
                entities.train_number = state.last_train

    if (
        active_intent == "trains_between"
        and entities.travel_date is not None
        and entities.from_station is None
        and entities.to_station is None
        and entities.at_station is None
    ):
        if state.last_from_station:
            entities.from_station = state.last_from_station
        if state.last_to_station:
            entities.to_station = state.last_to_station

    # 5. Ambiguous train name -> ask user to pick
    if entities.train_number is None and entities.train_candidates:
        state.pending_candidates = [
            CandidateOption(key=c.key, label=c.label) for c in entities.train_candidates
        ]
        state.pending_slot = "train"
        state.last_intent = active_intent
        qrs = [(f"{c.key} {c.label}", c.key) for c in entities.train_candidates]
        return SlotDecision(
            ready=False,
            intent=active_intent,
            entities=entities,
            ask_template_key="ask_disambiguate_train",
            ask_vars={"candidates": [{"number": c.key, "name": c.label} for c in entities.train_candidates]},
            quick_replies=qrs,
        )

    # 6. Ambiguous 'kal' date
    if entities.date_ambiguous:
        state.pending_slot = "date"
        state.last_intent = active_intent
        return SlotDecision(
            ready=False,
            intent=active_intent,
            entities=entities,
            ask_template_key="ask_disambiguate_date",
            ask_vars={"date_text": entities.date_text or "kal"},
            quick_replies=[("Tomorrow", "tomorrow"), ("Yesterday", "yesterday")],
        )

    # 7. Check required slots for active_intent
    required = REQUIRED_SLOTS.get(active_intent, [])
    for slot in required:
        if slot == "train" and not entities.train_number:
            state.pending_slot = "train"
            state.last_intent = active_intent
            return SlotDecision(
                ready=False,
                intent=active_intent,
                entities=entities,
                ask_template_key="ask_train_number",
                quick_replies=[("12951 Mumbai Rajdhani", "12951"), ("12124 Deccan Queen", "12124")],
            )
        if slot == "station" and not (
            entities.at_station or entities.to_station or entities.from_station
        ):
            state.pending_slot = "station"
            state.last_intent = active_intent
            return SlotDecision(
                ready=False,
                intent=active_intent,
                entities=entities,
                ask_template_key="ask_station",
                quick_replies=[("Pune (PUNE)", "PUNE"), ("Surat (ST)", "ST"), ("New Delhi (NDLS)", "NDLS")],
            )
        if slot == "from_station" and not entities.from_station:
            state.pending_slot = "from_station"
            state.last_intent = active_intent
            return SlotDecision(
                ready=False,
                intent=active_intent,
                entities=entities,
                ask_template_key="ask_from_station",
                quick_replies=[("Pune (PUNE)", "PUNE"), ("Mumbai (CSMT)", "CSMT")],
            )
        if slot == "to_station" and not entities.to_station:
            state.pending_slot = "to_station"
            state.last_intent = active_intent
            return SlotDecision(
                ready=False,
                intent=active_intent,
                entities=entities,
                ask_template_key="ask_to_station",
                quick_replies=[("New Delhi (NDLS)", "NDLS"), ("Mumbai (CSMT)", "CSMT")],
            )

    return SlotDecision(ready=True, intent=active_intent, entities=entities)
