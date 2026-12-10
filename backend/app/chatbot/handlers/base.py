"""Shared handler context, BotReply, and helper utilities."""

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.chatbot.dialogue.state_manager import DialogueState
from app.chatbot.nlu.entity_extractor import ExtractedEntities
from app.providers.provider_factory import ProviderChain
from app.services.cache_service import CacheService


@dataclass
class HandlerContext:
    """Dependencies passed to every chat intent handler."""

    db: AsyncSession
    cache: CacheService
    chain: ProviderChain
    masked_text: str = ""
    reply_lang: str = "en"
    llm_client: Any | None = None


@dataclass
class BotReply:
    """Intermediate handler output rendered by ResponseBuilder."""

    text_key: str
    template_vars: dict[str, Any] = field(default_factory=dict)
    quick_replies: list[tuple[str, str]] = field(default_factory=list)
    card: dict[str, Any] | None = None
    data_age_seconds: int | None = None


def format_weekdays(runs_on: str) -> str:
    """Convert a 7-char Mon-Sun bitmask to a human-readable weekday list."""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    active = [names[i] for i, ch in enumerate(runs_on) if i < 7 and ch == "1"]
    if len(active) == 7:
        return "daily"
    return ", ".join(active) if active else "no scheduled days"


def age_minutes(age_seconds: int | None) -> int:
    """Convert seconds to rounded whole minutes."""
    if not age_seconds or age_seconds < 60:
        return 0
    return age_seconds // 60


class BaseHandler:
    """Base class for all RailMitra intent handlers."""

    async def handle(
        self,
        entities: ExtractedEntities,
        state: DialogueState,
        ctx: HandlerContext,
    ) -> BotReply:
        raise NotImplementedError
