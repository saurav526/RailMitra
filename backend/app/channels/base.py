"""Abstract channel interface, shared card-to-text formatter, and adapter helpers."""

import hashlib
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from fastapi import Request

from app.schemas.chat import ChatReply
from app.utils.time_utils import IST


@dataclass
class ChannelCapabilities:
    """Declares what a messaging channel supports."""

    supports_buttons: bool = False
    max_buttons: int = 3
    max_length: int = 4096
    supports_markdown: bool = False
    supports_location: bool = False


@dataclass
class IncomingMessage:
    """Normalized incoming message parsed from any channel webhook."""

    channel: str
    user_ref: str
    session_id: str
    message_id: str
    text: str
    is_supported: bool = True
    unsupported_type: str | None = None
    command: str | None = None
    language_hint: str | None = None
    raw_phone: str | None = None


@dataclass
class OutgoingMessage:
    """Normalized outgoing message sent through a channel."""

    text: str
    buttons: list[tuple[str, str]] = field(default_factory=list)
    template_name: str | None = None
    template_params: list[str] = field(default_factory=list)
    language: str = "en"


def deterministic_session_uuid(channel: str, user_ref: str) -> str:
    """Map (channel, user_ref) to a deterministic UUID string for ChatEngine."""
    digest = hashlib.sha256(f"{channel}:{user_ref}".encode("utf-8")).digest()[:16]
    return str(uuid.UUID(bytes=digest))


def format_card_as_text(card: dict[str, Any] | None, markdown: bool = False) -> str:
    """Render a TrainStatusCard dict into a compact, consistent text block."""
    if not card:
        return ""

    train_no = card.get("train_no", "")
    train_name = card.get("train_name", "")
    status = str(card.get("status", "running")).upper()
    delay = int(card.get("delay_minutes") or 0)
    delay_str = "On time" if delay == 0 else (f"{delay}m late" if delay > 0 else f"{abs(delay)}m early")

    last_stn = card.get("last_crossed_station") or {}
    next_stn = card.get("next_station") or {}
    eta_iso = card.get("next_station_eta")
    eta_str = ""
    if eta_iso:
        try:
            dt = datetime.fromisoformat(str(eta_iso)).astimezone(IST)
            eta_str = dt.strftime("%I:%M %p").lstrip("0")
        except ValueError:
            eta_str = str(eta_iso)

    pf = card.get("expected_platform")
    pct = int(round(float(card.get("progress_percent") or 0)))

    header = f"*{train_no} {train_name}*" if markdown else f"{train_no} {train_name}"
    lines = [header, f"Status: {status} ({delay_str}) | Progress: {pct}%"]
    if last_stn:
        lines.append(f"Last crossed: {last_stn.get('name', last_stn.get('code', ''))}")
    if next_stn:
        nxt_line = f"Next: {next_stn.get('name', next_stn.get('code', ''))}"
        if eta_str:
            nxt_line += f" (ETA {eta_str})"
        if pf:
            nxt_line += f" [PF {pf}]"
        lines.append(nxt_line)
    if card.get("is_stale"):
        lines.append("Note: Showing cached update (live feed unavailable).")

    return "\n".join(lines)


def adapt_reply_for_channel(reply: ChatReply, caps: ChannelCapabilities) -> OutgoingMessage:
    """Convert a ChatReply into an OutgoingMessage respecting channel capabilities."""
    parts = [reply.text]
    if reply.card:
        card_txt = format_card_as_text(reply.card, markdown=caps.supports_markdown)
        if card_txt and card_txt not in reply.text:
            parts.append(card_txt)

    full_text = "\n\n".join(parts)
    if len(full_text) > caps.max_length:
        full_text = full_text[: caps.max_length - 3] + "..."

    buttons: list[tuple[str, str]] = []
    if caps.supports_buttons and reply.quick_replies:
        buttons = [(q.label[:20], q.payload) for q in reply.quick_replies[: caps.max_buttons]]

    return OutgoingMessage(
        text=full_text,
        buttons=buttons,
        language=reply.language,
    )


class Channel(ABC):
    """Abstract base class for messaging channels (Telegram, WhatsApp, SMS)."""

    name: str = "base"
    capabilities: ChannelCapabilities = ChannelCapabilities()

    @abstractmethod
    async def verify_request(self, request: Request, raw_body: bytes) -> bool:
        """Verify authenticity of an incoming webhook request."""

    @abstractmethod
    async def parse_incoming(self, payload: dict[str, Any]) -> IncomingMessage | None:
        """Parse channel webhook JSON into a normalized IncomingMessage."""

    @abstractmethod
    async def send(self, user_ref: str, message: OutgoingMessage) -> bool:
        """Send an OutgoingMessage to a user on this channel."""
