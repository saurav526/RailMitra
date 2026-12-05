"""Telegram and WhatsApp webhook endpoints with signature verification and idempotency."""

import json
import re
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.chat import get_chat_engine
from app.api.v1.trains import get_cache_service, get_chain
from app.channels.base import IncomingMessage, OutgoingMessage, adapt_reply_for_channel
from app.channels.telegram import TelegramChannel
from app.channels.whatsapp import WhatsAppChannel
from app.chatbot.engine import ChatEngine
from app.config import get_settings
from app.db.redis_client import get_redis_client
from app.db.session import get_db
from app.providers.provider_factory import ProviderChain
from app.services.cache_service import CacheService
from app.services.notification_service import NotificationService
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_in_mem_seen: set[str] = set()


def get_telegram_channel() -> TelegramChannel:
    return TelegramChannel()


def get_whatsapp_channel() -> WhatsAppChannel:
    return WhatsAppChannel()


async def _is_duplicate_message(message_id: str) -> bool:
    """Check and mark message_id in Redis (TTL 24h) to ensure webhook idempotency."""
    key = f"webhook:seen:{message_id}"
    try:
        client = get_redis_client()
        acquired = await client.set(key, "1", nx=True, ex=86400)
        return not bool(acquired)
    except Exception:
        if key in _in_mem_seen:
            return True
        _in_mem_seen.add(key)
        return False


async def _handle_channel_message(
    incoming: IncomingMessage,
    channel_adapter: TelegramChannel | WhatsAppChannel,
    db: AsyncSession,
    cache: CacheService,
    chain: ProviderChain,
    engine: ChatEngine,
) -> None:
    """Route normalized incoming message through commands, chat engine, and channel send."""
    if not incoming.is_supported:
        await channel_adapter.send(
            incoming.user_ref,
            OutgoingMessage(
                text="Please type your question as text (for example: 'Where is 12951 now?')."
            ),
        )
        return

    notif = NotificationService()
    cmd = incoming.command or ""
    text = incoming.text.strip()

    if cmd == "/start":
        await channel_adapter.send(
            incoming.user_ref,
            OutgoingMessage(
                text="Welcome to RailMitra! Ask about any train (e.g. 'Where is 12951 now?'), or use /track 12951 for live alerts.",
                buttons=[("Where is 12951?", "Where is 12951 now?"), ("Help", "/help")],
            ),
        )
        return

    if cmd == "/help":
        text = "help"
    elif cmd == "/language":
        await channel_adapter.send(
            incoming.user_ref,
            OutgoingMessage(
                text="Choose your language:",
                buttons=[
                    ("English", "reply in English"),
                    ("हिंदी", "हिंदी में बताओ"),
                    ("मराठी", "मराठीत सांगा"),
                ],
            ),
        )
        return
    elif cmd == "/track":
        m = re.search(r"\b(\d{5})\b", text)
        if not m:
            await channel_adapter.send(
                incoming.user_ref,
                OutgoingMessage(text="Please include a 5-digit train number, e.g. /track 12951"),
            )
            return
        train_no = m.group(1)
        await notif.subscribe_user(
            db, external_id=incoming.user_ref, channel=incoming.channel, train_number=train_no
        )
        await channel_adapter.send(
            incoming.user_ref,
            OutgoingMessage(text=f"Subscribed to live alerts for train {train_no}. Send /stop anytime to unsubscribe."),
        )
        return
    elif cmd == "/stop" or text.upper() == "STOP":
        count = await notif.unsubscribe_user(db, external_id=incoming.user_ref)
        await channel_adapter.send(
            incoming.user_ref,
            OutgoingMessage(text=f"Unsubscribed from {count} active alert(s)."),
        )
        return

    reply = await engine.process_message(
        session_id=incoming.session_id,
        raw_message=text,
        db=db,
        cache=cache,
        chain=chain,
        channel=incoming.channel,
        language_hint=incoming.language_hint,
    )
    out_msg = adapt_reply_for_channel(reply, channel_adapter.capabilities)
    await channel_adapter.send(incoming.user_ref, out_msg)


@router.post("/telegram", summary="Telegram Bot webhook")
async def telegram_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache_service),
    chain: ProviderChain = Depends(get_chain),
    engine: ChatEngine = Depends(get_chat_engine),
    tg: TelegramChannel = Depends(get_telegram_channel),
) -> dict[str, str]:
    """Verify Telegram secret token, deduplicate update_id, and reply."""
    raw_body = await request.body()
    if not await tg.verify_request(request, raw_body):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Telegram secret")

    payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
    incoming = await tg.parse_incoming(payload)
    if incoming is None:
        return {"status": "ignored"}

    if await _is_duplicate_message(incoming.message_id):
        return {"status": "duplicate"}

    await _handle_channel_message(incoming, tg, db, cache, chain, engine)
    return {"status": "ok"}


@router.get("/whatsapp", summary="WhatsApp Cloud API webhook verification")
async def whatsapp_verify(
    mode: str | None = Query(None, alias="hub.mode"),
    verify_token: str | None = Query(None, alias="hub.verify_token"),
    challenge: str | None = Query(None, alias="hub.challenge"),
) -> Response:
    """Complete Meta's GET webhook verification handshake."""
    expected = get_settings().WHATSAPP_VERIFY_TOKEN
    if mode == "subscribe" and expected and verify_token == expected and challenge is not None:
        return Response(content=challenge, media_type="text/plain")
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")


@router.post("/whatsapp", summary="WhatsApp Cloud API webhook")
async def whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache_service),
    chain: ProviderChain = Depends(get_chain),
    engine: ChatEngine = Depends(get_chat_engine),
    wa: WhatsAppChannel = Depends(get_whatsapp_channel),
) -> dict[str, str]:
    """Verify X-Hub-Signature-256 on raw body, deduplicate, and process asynchronously."""
    raw_body = await request.body()
    if not await wa.verify_request(request, raw_body):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid WhatsApp signature")

    payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
    incoming = await wa.parse_incoming(payload)
    if incoming is None:
        return {"status": "ignored"}

    if await _is_duplicate_message(incoming.message_id):
        return {"status": "duplicate"}

    await wa.mark_customer_window(incoming.user_ref)
    background_tasks.add_task(_handle_channel_message, incoming, wa, db, cache, chain, engine)
    return {"status": "accepted"}
