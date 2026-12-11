"""Chat API endpoints: POST /chat, GET /chat/suggestions, PUT /sessions/{id}/language."""

import inspect
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.trains import get_cache_service, get_chain
from app.chatbot.engine import ChatEngine, get_chat_engine
from app.chatbot.language.transliteration import devanagari_to_ascii_digits
from app.chatbot.safety.detector import (
    build_emergency_reply,
    build_responder_context_block,
    detect_emergency,
    increment_emergency_metric,
)
from app.config import get_settings
from app.db.session import get_db, get_session_maker
from app.models.chat_log import ChatLog
from app.providers.provider_factory import ProviderChain
from app.schemas.chat import ChatReply, ChatRequest, LanguagePreferenceRequest, QuickReply
from app.services.cache_service import CacheService
from app.services.train_service import get_live_status_service
from app.utils.pii import scrub_pii
from app.utils.rate_limiter import check_rate_limit

router = APIRouter(prefix="/chat", tags=["chat"])
sessions_router = APIRouter(prefix="/sessions", tags=["chat"])

_SUGGESTIONS_BY_LANG: dict[str, list[tuple[str, str]]] = {
    "en": [
        ("Where is 12951 now?", "Where is 12951 now?"),
        ("Mumbai Rajdhani delay", "How late is 12951?"),
        ("12627 platform at Pune", "Which platform will 12627 come at Pune?"),
        ("Pune to Delhi tomorrow", "Trains from Pune to Delhi tomorrow"),
    ],
    "hi": [
        ("12951 कहाँ है?", "12951 कहाँ है?"),
        ("मुंबई राजधानी कितनी लेट है?", "मुंबई राजधानी कितनी लेट है?"),
        ("12627 पुणे प्लेटफॉर्म", "12627 पुणे के किस प्लेटफॉर्म पर आएगी?"),
        ("पुणे से दिल्ली ट्रेनें", "पुणे से दिल्ली कल कौन सी ट्रेन है?"),
    ],
    "mr": [
        ("12951 कुठे आहे?", "12951 आता कुठे आहे?"),
        ("डेक्कन क्वीन किती उशिरा आहे?", "डेक्कन क्वीन किती उशिरा आहे?"),
        ("12627 पुणे फलाट", "12627 पुणे येथे कोणत्या प्लॅटफॉर्मवर येईल?"),
        ("पुणे ते दिल्ली गाड्या", "पुणे पासून दिल्ली पर्यंत उद्या गाड्या"),
    ],
    "hi-Latn": [
        ("12951 kahan hai?", "12951 kahan hai abhi?"),
        ("Mumbai Rajdhani kitni late hai?", "Mumbai Rajdhani kitni late hai?"),
        ("12627 Pune platform", "12627 Pune par kis platform par aayegi?"),
        ("Pune se Delhi kal trains", "Pune se Delhi kal kaun si train hai?"),
    ],
}


async def _chat_rate_limit(request: Request, body: ChatRequest) -> None:
    """Enforce sliding-window rate limits per IP and per session_id."""
    client_ip = request.client.host if request.client else "unknown"
    ip_ok, _ = await check_rate_limit(f"chat:ip:{client_ip}")
    sess_ok, _ = await check_rate_limit(f"chat:session:{body.session_id}")
    if not (ip_ok and sess_ok):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Chat rate limit exceeded. Please wait a moment.",
        )


async def _get_optional_db(request: Request):
    """Yield overridden DB session in tests, real AsyncSession in prod, or None if DB is down."""
    override = request.app.dependency_overrides.get(get_db)
    if override is not None:
        res = override()
        if hasattr(res, "__aiter__"):
            async for s in res:
                yield s
                return
        yield await res if inspect.isawaitable(res) else res
        return
    session = None
    try:
        maker = get_session_maker()
        session = maker()
    except Exception:
        session = None
    if session is None:
        yield None
        return
    async with session:
        yield session


@router.post("", response_model=ChatReply, summary="Send a message to RailMitra")
async def chat_endpoint(
    request: Request,
    body: ChatRequest,
    db: AsyncSession | None = Depends(_get_optional_db),
    cache: CacheService = Depends(get_cache_service),
    chain: ProviderChain = Depends(get_chain),
    engine: ChatEngine = Depends(get_chat_engine),
) -> ChatReply:
    """Process a natural-language user query and return a structured BotReply."""
    emerg = detect_emergency(body.message)
    if emerg.is_emergency:
        increment_emergency_metric(emerg.category)
        responder_ctx = ""
        m_train = re.search(r"\b(\d{5})\b", devanagari_to_ascii_digits(body.message))
        if m_train:
            try:
                detail, _, age_sec = await get_live_status_service(
                    db, cache, chain, m_train.group(1)
                )
                is_mock = get_settings().LIVE_DATA_PROVIDER == "mock"
                responder_ctx = build_responder_context_block(
                    lang=body.language_hint or "en",
                    train_no=detail.train_no,
                    train_name=detail.train_name,
                    last_station=detail.last_crossed_station.name if detail.last_crossed_station else None,
                    next_station=detail.next_station.name if detail.next_station else None,
                    next_eta=detail.next_station_eta,
                    data_age_seconds=age_sec,
                    is_mock=is_mock,
                )
            except Exception:
                pass
        reply = build_emergency_reply(
            body.message,
            session_id=str(body.session_id),
            category=emerg.category,
            language_hint=body.language_hint,
            responder_context=responder_ctx,
        )
        try:
            masked_emerg, _ = scrub_pii(body.message)
            db.add(
                ChatLog(
                    session_id=str(body.session_id),
                    channel=body.channel,
                    language=reply.language,
                    reply_language=reply.language,
                    code_mixed=False,
                    user_message=masked_emerg,
                    bot_response=reply.text,
                    intent=reply.intent,
                    confidence=1.0,
                    latency_ms=1,
                    used_llm=False,
                    is_emergency=True,
                    emergency_category=emerg.category,
                    needs_review=True,
                )
            )
            await db.commit()
        except Exception:
            pass
        return reply

    await _chat_rate_limit(request, body)
    if db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable.",
        )
    return await engine.process_message(
        session_id=str(body.session_id),
        raw_message=body.message,
        db=db,
        cache=cache,
        chain=chain,
        channel=body.channel,
        language_hint=body.language_hint,
    )


@router.get("/suggestions", response_model=list[QuickReply], summary="Localized starter quick replies")
async def chat_suggestions_endpoint(
    lang: str = Query("en", description="Language code: en, hi, mr, hi-Latn"),
) -> list[QuickReply]:
    """Return localized starter quick-reply chips for new chat sessions."""
    items = _SUGGESTIONS_BY_LANG.get(lang, _SUGGESTIONS_BY_LANG["en"])
    return [QuickReply(label=lbl, payload=pay) for lbl, pay in items]


@sessions_router.put("/{session_id}/language", summary="Set preferred language for a session")
async def set_session_language_endpoint(
    session_id: UUID,
    body: LanguagePreferenceRequest,
    engine: ChatEngine = Depends(get_chat_engine),
) -> dict[str, str]:
    """Explicitly override detected language for all subsequent turns in this session."""
    sid = str(session_id)
    state = await engine.state_manager.load(sid)
    state.preferred_language = body.language
    state.last_detected_language = body.language
    state.pending_switch_language = None
    state.pending_switch_count = 0
    await engine.state_manager.save(state)
    return {"session_id": sid, "preferred_language": body.language}
