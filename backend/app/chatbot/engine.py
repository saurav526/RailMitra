"""End-to-end multilingual RailMitra chatbot orchestration engine."""

import re
import time
import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.chatbot.dialogue.fallback import build_fallback_reply
from app.chatbot.dialogue.slot_filling import resolve_slots
from app.chatbot.dialogue.state_manager import StateManager
from app.chatbot.handlers.arrival_departure import ArrivalDepartureHandler
from app.chatbot.handlers.base import BaseHandler, BotReply, HandlerContext
from app.chatbot.handlers.cancellations import CancellationsHandler
from app.chatbot.handlers.delay_info import DelayInfoHandler
from app.chatbot.handlers.live_status import LiveStatusHandler
from app.chatbot.handlers.platform_info import PlatformInfoHandler
from app.chatbot.handlers.pnr_status import PNRStatusHandler
from app.chatbot.handlers.rules_kb import RulesKBHandler
from app.chatbot.handlers.seat_availability import SeatAvailabilityHandler
from app.chatbot.handlers.smalltalk import SmalltalkHandler
from app.chatbot.handlers.train_schedule import TrainScheduleHandler
from app.chatbot.handlers.trains_between import TrainsBetweenHandler
from app.chatbot.language.detector import (
    detect_language_full,
    resolve_reply_language,
)
from app.chatbot.language.transliteration import normalize_hinglish, prepare_for_classifier
from app.chatbot.llm.prompts import (
    CLARIFICATION_CODE_TO_TEMPLATE,
    get_llm_metrics,
    run_llm_nlu_fallback,
)
from app.chatbot.nlu.entity_extractor import EntityCatalog, extract_date, extract_entities
from app.chatbot.nlu.intent_classifier import IntentClassifier, get_intent_classifier
from app.chatbot.responses.builder import ResponseBuilder, get_response_builder
from app.chatbot.safety.detector import (
    build_emergency_reply,
    detect_emergency,
    increment_emergency_metric,
)
from app.models.chat_log import ChatLog
from app.providers.provider_factory import ProviderChain
from app.schemas.chat import ChatReply, QuickReply
from app.services.cache_service import CacheService
from app.utils.logger import get_logger
from app.utils.pii import scrub_pii

logger = get_logger(__name__)

_CATALOG_CACHE: dict[str, tuple[float, EntityCatalog]] = {}
_CATALOG_TTL_SECONDS = 120.0


async def _get_cached_catalog(db: AsyncSession) -> EntityCatalog:
    """Cache EntityCatalog briefly per DB URL to avoid reloading all tables per chat turn."""
    bind = None
    if hasattr(db, "get_bind"):
        bind = db.get_bind()
    elif hasattr(db, "_sync") and hasattr(db._sync, "get_bind"):
        bind = db._sync.get_bind()
    url_key = str(getattr(bind, "url", id(bind) if bind is not None else "default"))
    now = time.monotonic()
    cached = _CATALOG_CACHE.get(url_key)
    if cached is not None and (now - cached[0]) < _CATALOG_TTL_SECONDS:
        return cached[1]
    loaded = await EntityCatalog.load_from_db(db)
    if loaded.trains_by_number:
        _CATALOG_CACHE[url_key] = (now, loaded)
    return loaded

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_message(text: str) -> str:
    """Trim whitespace, strip control characters, and cap at 500 chars."""
    cleaned = _CONTROL_CHARS_RE.sub("", text).strip()
    return cleaned[:500]


def _build_handlers() -> dict[str, BaseHandler]:
    return {
        "live_status": LiveStatusHandler(),
        "arrival_time": ArrivalDepartureHandler(mode="arrival"),
        "departure_time": ArrivalDepartureHandler(mode="departure"),
        "delay_info": DelayInfoHandler(),
        "platform_info": PlatformInfoHandler(),
        "trains_between": TrainsBetweenHandler(),
        "train_schedule": TrainScheduleHandler(),
        "cancellations": CancellationsHandler(),
        "pnr_status": PNRStatusHandler(),
        "seat_availability": SeatAvailabilityHandler(),
        "rules_question": RulesKBHandler(),
        "greeting": SmalltalkHandler("greeting"),
        "thanks": SmalltalkHandler("thanks"),
        "goodbye": SmalltalkHandler("goodbye"),
        "help": SmalltalkHandler("help"),
        "out_of_scope": SmalltalkHandler("out_of_scope"),
    }


class ChatEngine:
    """Orchestrates sanitize -> PII scrub -> language -> NLU -> dialogue -> handler -> template."""

    def __init__(
        self,
        classifier: IntentClassifier | None = None,
        builder: ResponseBuilder | None = None,
        state_manager: StateManager | None = None,
        llm_client: Any | None = None,
    ) -> None:
        self.classifier = classifier or get_intent_classifier()
        self.builder = builder or get_response_builder()
        self.state_manager = state_manager or StateManager()
        self.llm_client = llm_client
        self.handlers = _build_handlers()

    async def process_message(
        self,
        session_id: str,
        raw_message: str,
        db: AsyncSession,
        cache: CacheService,
        chain: ProviderChain,
        channel: str = "web",
        language_hint: str | None = None,
        catalog: EntityCatalog | None = None,
    ) -> ChatReply:
        t0 = time.monotonic()
        metrics = get_llm_metrics()
        metrics.total_chat_turns += 1

        # 1. Sanitize
        sanitized = sanitize_message(raw_message)

        # 1a. Emergency & Safety bypass (before PII scrub, language, NLU, LLM, or rate limit)
        emerg = detect_emergency(sanitized)
        if emerg.is_emergency:
            increment_emergency_metric(emerg.category)
            masked_emerg, _ = scrub_pii(sanitized)
            reply = build_emergency_reply(
                sanitized,
                session_id=session_id,
                category=emerg.category,
                language_hint=language_hint,
            )
            try:
                db.add(
                    ChatLog(
                        session_id=session_id,
                        channel=channel,
                        language=reply.language,
                        reply_language=reply.language,
                        code_mixed=False,
                        user_message=masked_emerg,
                        bot_response=reply.text,
                        intent=reply.intent,
                        confidence=1.0,
                        latency_ms=int((time.monotonic() - t0) * 1000),
                        used_llm=False,
                        is_emergency=True,
                        emergency_category=emerg.category,
                        needs_review=True,
                    )
                )
                await db.commit()
            except Exception as exc:
                logger.warning("Failed to persist emergency ChatLog: %s", exc)
            return reply

        # 2. PII scrub
        masked_text, pii_data = scrub_pii(sanitized)

        # 3. Language detection, stickiness & 4. Normalization
        detected = detect_language_full(masked_text, hint=language_hint)
        state = await self.state_manager.load(session_id)
        reply_lang = resolve_reply_language(
            masked_text, detected, state, language_hint=language_hint
        )
        reply_script = "Deva" if reply_lang in ("hi", "mr") else "Latn"

        norm_text = normalize_hinglish(masked_text)
        clf_text = prepare_for_classifier(masked_text)

        # 5. Load catalog, extract entities & classify intent
        entity_catalog = catalog or await _get_cached_catalog(db)
        entities = extract_entities(masked_text, norm_text, entity_catalog)
        if pii_data.get("pnr"):
            entities.pnr = pii_data["pnr"][0]

        pred = self.classifier.predict(clf_text)
        active_intent = pred.intent
        confidence = pred.confidence
        used_llm = False
        llm_clarify_key: str | None = None

        # 6. Optional Gemini LLM fallback on LOW confidence or ambiguous entity
        has_pending = bool(state.pending_slot or state.pending_candidates)
        needs_llm = (not has_pending) and (
            pred.band == "LOW" or (bool(entities.train_candidates) and entities.train_number is None)
        )
        if needs_llm:
            llm_out = await run_llm_nlu_fallback(
                masked_text,
                entity_catalog,
                recent_turns=state.recent_turns,
                llm_client=self.llm_client,
            )
            if llm_out is not None:
                used_llm = True
                active_intent = llm_out.intent
                confidence = llm_out.confidence
                if llm_out.needs_clarification and llm_out.clarification_code:
                    llm_clarify_key = CLARIFICATION_CODE_TO_TEMPLATE.get(llm_out.clarification_code)
                if llm_out.train_number:
                    entities.train_number = llm_out.train_number
                    entities.train_name = entity_catalog.trains_by_number.get(llm_out.train_number)
                    entities.train_candidates = []
                if llm_out.from_station:
                    entities.from_station = llm_out.from_station
                if llm_out.to_station:
                    entities.to_station = llm_out.to_station
                if llm_out.date_text and entities.travel_date is None:
                    d_val, _, _ = extract_date(llm_out.date_text)
                    entities.travel_date = d_val

        # 7. Dialogue slot resolution or rule-based fallback
        has_followup_entity = bool(
            entities.train_number
            or (entities.travel_date is not None and state.last_intent is not None)
        )
        bot_reply: BotReply
        if llm_clarify_key is not None:
            final_intent = active_intent
            bot_reply = BotReply(text_key=llm_clarify_key)
        elif pred.band == "LOW" and not used_llm and not has_pending and not has_followup_entity:
            fb_key, fb_qrs = build_fallback_reply(state)
            bot_reply = BotReply(text_key=fb_key, quick_replies=fb_qrs)
            final_intent = "fallback"
        else:
            decision = resolve_slots(norm_text, active_intent, entities, state)
            final_intent = decision.intent
            if not decision.ready:
                bot_reply = BotReply(
                    text_key=decision.ask_template_key or "fallback_clarify",
                    template_vars=decision.ask_vars or {},
                    quick_replies=decision.quick_replies or [],
                )
            else:
                state.consecutive_failures = 0
                handler = self.handlers.get(final_intent, self.handlers["out_of_scope"])
                ctx = HandlerContext(
                    db=db,
                    cache=cache,
                    chain=chain,
                    masked_text=masked_text,
                    reply_lang=reply_lang,
                    llm_client=self.llm_client,
                )
                bot_reply = await handler.handle(decision.entities, state, ctx)

                # Update dialogue memory after successful turn
                if decision.entities.train_number:
                    state.last_train = decision.entities.train_number
                if decision.entities.at_station or decision.entities.to_station:
                    state.last_station = decision.entities.at_station or decision.entities.to_station
                if decision.entities.from_station:
                    state.last_from_station = decision.entities.from_station
                if decision.entities.to_station:
                    state.last_to_station = decision.entities.to_station
                if decision.entities.travel_date:
                    state.last_date = decision.entities.travel_date
                state.last_intent = final_intent

        # Localize train/station names in template_vars from DB catalog when available
        _localize_template_vars(bot_reply.template_vars, entity_catalog, reply_lang)

        # 8. Render text
        rendered_text = self.builder.render(
            bot_reply.text_key,
            variables=bot_reply.template_vars,
            language=reply_lang,
            variant_seed=f"{session_id}:{state.turn_count}:{final_intent}",
        )

        # 9. Save state & persist ChatLog (masked only!)
        state.turn_count += 1
        state.recent_turns = (state.recent_turns + [{"role": "user", "text": masked_text}])[-2:]
        await self.state_manager.save(state)

        latency_ms = int((time.monotonic() - t0) * 1000)
        try:
            db.add(
                ChatLog(
                    session_id=session_id,
                    channel=channel,
                    language=detected.language,
                    reply_language=reply_lang,
                    code_mixed=detected.code_mixed,
                    user_message=masked_text,
                    bot_response=rendered_text,
                    intent=final_intent,
                    confidence=confidence,
                    latency_ms=latency_ms,
                    used_llm=used_llm,
                )
            )
            await db.commit()
        except Exception as exc:
            logger.warning("Could not persist ChatLog: %s", exc)

        return ChatReply(
            text=rendered_text,
            quick_replies=[QuickReply(label=lbl, payload=pay) for lbl, pay in bot_reply.quick_replies],
            card=bot_reply.card,
            session_id=session_id,
            intent=final_intent,
            confidence=confidence,
            language=reply_lang,
            script=reply_script,
            code_mixed=detected.code_mixed,
            data_age_seconds=bot_reply.data_age_seconds,
            used_llm=used_llm,
        )


def _localize_template_vars(
    vars_dict: dict[str, Any], catalog: EntityCatalog, reply_lang: str
) -> None:
    """Replace train_name and station names with DB name_hi/name_mr when replying in Devanagari."""
    if reply_lang not in ("hi", "mr"):
        return
    t_no = vars_dict.get("train_no")
    if t_no and t_no in catalog.trains_by_number_hi:
        vars_dict["train_name"] = catalog.trains_by_number_hi[t_no]

    stn_map = catalog.stations_by_code_mr if reply_lang == "mr" else catalog.stations_by_code_hi
    for code_key, name_key in (
        ("last_station_code", "last_station"),
        ("next_station_code", "next_station"),
        ("station_code", "station_name"),
    ):
        code = vars_dict.get(code_key)
        if code and code in stn_map:
            vars_dict[name_key] = stn_map[code]


_engine: ChatEngine | None = None


def get_chat_engine() -> ChatEngine:
    """Return the shared ChatEngine singleton."""
    global _engine
    if _engine is None:
        _engine = ChatEngine()
    return _engine
