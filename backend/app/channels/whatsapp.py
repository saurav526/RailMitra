"""WhatsApp Business Cloud API (Meta) channel adapter with HMAC, windowing, and phone privacy."""

import base64
import hashlib
import hmac
from pathlib import Path
from typing import Any

import httpx
import yaml
from fastapi import Request

from app.channels.base import (
    Channel,
    ChannelCapabilities,
    IncomingMessage,
    OutgoingMessage,
    deterministic_session_uuid,
)
from app.config import get_settings
from app.db.redis_client import get_redis_client
from app.utils.logger import get_logger

logger = get_logger(__name__)

_TEMPLATES_PATH = Path(__file__).resolve().parents[2] / "config" / "whatsapp_templates.yaml"


def hash_phone(phone: str, salt: str | None = None) -> str:
    """Return a salted SHA-256 hash of a phone number (never store/log raw numbers)."""
    s = salt if salt is not None else get_settings().PHONE_HASH_SALT
    return hashlib.sha256(f"{s}:{phone.strip()}".encode("utf-8")).hexdigest()


def encrypt_phone(phone: str, key: str | None = None) -> str:
    """Encrypt phone number using a rotatable env key (authenticated XOR-stream + HMAC)."""
    secret = (key if key is not None else get_settings().PHONE_ENCRYPTION_KEY) or "dev-only-key"
    key_bytes = hashlib.sha256(secret.encode("utf-8")).digest()
    raw = phone.strip().encode("utf-8")
    cipher = bytes(b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(raw))
    tag = hmac.new(key_bytes, cipher, hashlib.sha256).digest()[:8]
    return base64.urlsafe_b64encode(tag + cipher).decode("ascii")


def decrypt_phone(token: str, key: str | None = None) -> str:
    """Decrypt phone number encrypted by `encrypt_phone`."""
    secret = (key if key is not None else get_settings().PHONE_ENCRYPTION_KEY) or "dev-only-key"
    key_bytes = hashlib.sha256(secret.encode("utf-8")).digest()
    blob = base64.urlsafe_b64decode(token.encode("ascii"))
    tag, cipher = blob[:8], blob[8:]
    expected_tag = hmac.new(key_bytes, cipher, hashlib.sha256).digest()[:8]
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid phone cipher tag")
    raw = bytes(b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(cipher))
    return raw.decode("utf-8")


def load_whatsapp_templates() -> dict[str, Any]:
    """Load approved/proposed WhatsApp template definitions."""
    if not _TEMPLATES_PATH.exists():
        return {}
    with _TEMPLATES_PATH.open(encoding="utf-8-sig") as f:
        return yaml.safe_load(f) or {}


class WhatsAppChannel(Channel):
    """WhatsApp Cloud API adapter with 24h windowing and template fallback."""

    name = "whatsapp"
    capabilities = ChannelCapabilities(
        supports_buttons=True,
        max_buttons=3,
        max_length=4096,
        supports_markdown=False,
        supports_location=True,
    )

    def __init__(self, mock_mode: bool | None = None, redis_client: Any | None = None) -> None:
        settings = get_settings()
        self.mock_mode = mock_mode if mock_mode is not None else settings.WHATSAPP_MOCK_MODE
        self.app_secret = settings.WHATSAPP_APP_SECRET
        self.access_token = settings.WHATSAPP_ACCESS_TOKEN
        self.phone_number_id = settings.WHATSAPP_PHONE_NUMBER_ID
        self._redis = redis_client
        self.sent_messages: list[dict[str, Any]] = []

    async def verify_request(self, request: Request, raw_body: bytes) -> bool:
        """Constant-time HMAC-SHA256 verification of X-Hub-Signature-256 on RAW body."""
        secret = self.app_secret or get_settings().WHATSAPP_APP_SECRET
        if not secret:
            return False
        sig_header = request.headers.get("X-Hub-Signature-256", "")
        if not sig_header.startswith("sha256="):
            return False
        expected = "sha256=" + hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(sig_header.encode("utf-8"), expected.encode("utf-8"))

    async def parse_incoming(self, payload: dict[str, Any]) -> IncomingMessage | None:
        try:
            msg = payload["entry"][0]["changes"][0]["value"]["messages"][0]
        except (KeyError, IndexError, TypeError):
            return None

        raw_from = str(msg.get("from", "")).strip()
        msg_id = str(msg.get("id", "")).strip()
        msg_type = str(msg.get("type", ""))
        if not raw_from or not msg_id:
            return None

        phone_hashed = hash_phone(raw_from)
        session_id = deterministic_session_uuid("whatsapp", phone_hashed)

        if msg_type == "text":
            body = str(msg.get("text", {}).get("body", "")).strip()
            return IncomingMessage(
                channel="whatsapp",
                user_ref=raw_from,
                session_id=session_id,
                message_id=f"wa:{msg_id}",
                text=body,
                raw_phone=raw_from,
            )

        if msg_type == "interactive":
            inter = msg.get("interactive", {})
            reply_obj = inter.get("button_reply") or inter.get("list_reply") or {}
            chosen = str(reply_obj.get("id") or reply_obj.get("title") or "").strip()
            if not chosen:
                return None
            return IncomingMessage(
                channel="whatsapp",
                user_ref=raw_from,
                session_id=session_id,
                message_id=f"wa:{msg_id}",
                text=chosen,
                raw_phone=raw_from,
            )

        return IncomingMessage(
            channel="whatsapp",
            user_ref=raw_from,
            session_id=session_id,
            message_id=f"wa:{msg_id}",
            text="",
            is_supported=False,
            unsupported_type=msg_type,
            raw_phone=raw_from,
        )

    async def mark_customer_window(self, user_ref: str) -> None:
        """Record user interaction timestamp for 24h customer-service window."""
        key = f"wa:window:{hash_phone(user_ref)}"
        try:
            client = self._redis if self._redis is not None else get_redis_client()
            await client.set(key, "1", ex=86400)
        except Exception:
            pass

    async def is_within_window(self, user_ref: str) -> bool:
        """Return True if user sent a message within the last 24 hours."""
        key = f"wa:window:{hash_phone(user_ref)}"
        try:
            client = self._redis if self._redis is not None else get_redis_client()
            return bool(await client.get(key))
        except Exception:
            return False

    async def send(self, user_ref: str, message: OutgoingMessage) -> bool:
        """Send free-form/interactive message inside 24h window, or template outside."""
        in_window = await self.is_within_window(user_ref)

        if not in_window and message.template_name:
            payload: dict[str, Any] = {
                "messaging_product": "whatsapp",
                "to": user_ref,
                "type": "template",
                "template": {
                    "name": message.template_name,
                    "language": {"code": message.language.split("-")[0]},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [{"type": "text", "text": p} for p in message.template_params],
                        }
                    ],
                },
            }
        elif message.buttons and len(message.buttons) <= 3:
            payload = {
                "messaging_product": "whatsapp",
                "to": user_ref,
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {"text": message.text[:1024]},
                    "action": {
                        "buttons": [
                            {"type": "reply", "reply": {"id": cb[:256], "title": lbl[:20]}}
                            for lbl, cb in message.buttons
                        ]
                    },
                },
            }
        elif message.buttons:
            payload = {
                "messaging_product": "whatsapp",
                "to": user_ref,
                "type": "interactive",
                "interactive": {
                    "type": "list",
                    "body": {"text": message.text[:1024]},
                    "action": {
                        "button": "Options",
                        "sections": [
                            {
                                "title": "Quick Actions",
                                "rows": [
                                    {"id": cb[:200], "title": lbl[:24]}
                                    for lbl, cb in message.buttons[:10]
                                ],
                            }
                        ],
                    },
                },
            }
        else:
            payload = {
                "messaging_product": "whatsapp",
                "to": user_ref,
                "type": "text",
                "text": {"body": message.text[:4096]},
            }

        if self.mock_mode or not (self.access_token and self.phone_number_id):
            self.sent_messages.append(payload)
            logger.info("[WHATSAPP MOCK] Sent type=%s to %s", payload["type"], hash_phone(user_ref)[:8])
            return True

        url = f"https://graph.facebook.com/v20.0/{self.phone_number_id}/messages"
        headers = {"Authorization": f"Bearer {self.access_token}"}
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            return resp.status_code in (200, 201)
