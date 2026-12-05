"""SMS channel stub (160-char plain text, mock provider only)."""

from typing import Any

from fastapi import Request

from app.channels.base import (
    Channel,
    ChannelCapabilities,
    IncomingMessage,
    OutgoingMessage,
    deterministic_session_uuid,
)
from app.utils.logger import get_logger

logger = get_logger(__name__)


class SMSChannel(Channel):
    """Mock SMS channel adapter capped at 160 characters."""

    name = "sms"
    capabilities = ChannelCapabilities(
        supports_buttons=False,
        max_buttons=0,
        max_length=160,
        supports_markdown=False,
        supports_location=False,
    )

    def __init__(self) -> None:
        self.sent_messages: list[tuple[str, str]] = []

    async def verify_request(self, request: Request, raw_body: bytes) -> bool:
        return True

    async def parse_incoming(self, payload: dict[str, Any]) -> IncomingMessage | None:
        sender = str(payload.get("from", "")).strip()
        body = str(payload.get("body", "")).strip()
        msg_id = str(payload.get("message_id", f"sms-{hash(body)}"))
        if not sender or not body:
            return None
        return IncomingMessage(
            channel="sms",
            user_ref=sender,
            session_id=deterministic_session_uuid("sms", sender),
            message_id=msg_id,
            text=body,
        )

    async def send(self, user_ref: str, message: OutgoingMessage) -> bool:
        text = message.text
        if len(text) > 160:
            text = text[:157] + "..."
        self.sent_messages.append((user_ref, text))
        logger.info("[SMS MOCK] Sent %d chars to %s", len(text), user_ref[:4] + "****")
        return True
