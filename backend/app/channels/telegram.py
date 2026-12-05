"""Telegram Bot API channel adapter (webhook + local long-polling)."""

import asyncio
import hmac
from typing import Any

import httpx
from fastapi import Request

from app.channels.base import (
    Channel,
    ChannelCapabilities,
    IncomingMessage,
    OutgoingMessage,
    deterministic_session_uuid,
)
from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class TelegramChannel(Channel):
    """Telegram Bot API channel supporting inline keyboards and Devanagari UTF-8."""

    name = "telegram"
    capabilities = ChannelCapabilities(
        supports_buttons=True,
        max_buttons=4,
        max_length=4096,
        supports_markdown=True,
        supports_location=True,
    )

    def __init__(self, mock_mode: bool | None = None) -> None:
        settings = get_settings()
        self.mock_mode = mock_mode if mock_mode is not None else settings.TELEGRAM_MOCK_MODE
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.webhook_secret = settings.TELEGRAM_WEBHOOK_SECRET
        self.sent_messages: list[dict[str, Any]] = []

    async def verify_request(self, request: Request, raw_body: bytes) -> bool:
        """Constant-time check of X-Telegram-Bot-Api-Secret-Token."""
        expected = self.webhook_secret or get_settings().TELEGRAM_WEBHOOK_SECRET
        if not expected:
            return False
        provided = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))

    async def parse_incoming(self, payload: dict[str, Any]) -> IncomingMessage | None:
        update_id = payload.get("update_id")
        if update_id is None:
            return None

        # 1. Callback query (inline keyboard button press)
        if "callback_query" in payload:
            cq = payload["callback_query"]
            chat_id = str(cq.get("message", {}).get("chat", {}).get("id", ""))
            data = str(cq.get("data", "")).strip()
            if not chat_id or not data:
                return None
            return IncomingMessage(
                channel="telegram",
                user_ref=chat_id,
                session_id=deterministic_session_uuid("telegram", chat_id),
                message_id=f"tg:{update_id}",
                text=data,
            )

        # 2. Standard message
        msg = payload.get("message")
        if not isinstance(msg, dict):
            return None
        chat_id = str(msg.get("chat", {}).get("id", ""))
        if not chat_id:
            return None

        text = msg.get("text")
        if not isinstance(text, str) or not text.strip():
            # Unsupported media type (photo, sticker, voice, etc.)
            unsupported = next(
                (k for k in ("photo", "sticker", "voice", "video", "document") if k in msg),
                "media",
            )
            return IncomingMessage(
                channel="telegram",
                user_ref=chat_id,
                session_id=deterministic_session_uuid("telegram", chat_id),
                message_id=f"tg:{update_id}",
                text="",
                is_supported=False,
                unsupported_type=unsupported,
            )

        cleaned = text.strip()
        command = cleaned.split()[0].lower() if cleaned.startswith("/") else None
        return IncomingMessage(
            channel="telegram",
            user_ref=chat_id,
            session_id=deterministic_session_uuid("telegram", chat_id),
            message_id=f"tg:{update_id}",
            text=cleaned,
            command=command,
        )

    async def send(self, user_ref: str, message: OutgoingMessage) -> bool:
        payload: dict[str, Any] = {
            "chat_id": user_ref,
            "text": message.text,
            "parse_mode": "Markdown",
        }
        if message.buttons:
            payload["reply_markup"] = {
                "inline_keyboard": [
                    [{"text": lbl, "callback_data": cb[:64]}] for lbl, cb in message.buttons
                ]
            }

        if self.mock_mode or not self.bot_token:
            self.sent_messages.append(payload)
            logger.info("[TELEGRAM MOCK] Sent message to chat %s", user_ref[:6])
            return True

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, json=payload)
            return resp.status_code == 200

    async def run_polling_once(self, offset: int = 0) -> int:
        """Fetch updates once via getUpdates for local TELEGRAM_MODE=polling."""
        if not self.bot_token:
            return offset
        url = f"https://api.telegram.org/bot{self.bot_token}/getUpdates"
        async with httpx.AsyncClient(timeout=35.0) as client:
            resp = await client.get(url, params={"offset": offset, "timeout": 25})
            if resp.status_code != 200:
                return offset
            data = resp.json()
            for upd in data.get("result", []):
                offset = max(offset, int(upd["update_id"]) + 1)
            return offset


async def run_polling_loop() -> None:  # pragma: no cover - CLI helper
    """Long-polling loop for local Telegram testing without a public URL."""
    ch = TelegramChannel(mock_mode=False)
    offset = 0
    logger.info("Starting Telegram long-polling loop...")
    while True:
        offset = await ch.run_polling_once(offset)
        await asyncio.sleep(1.0)
