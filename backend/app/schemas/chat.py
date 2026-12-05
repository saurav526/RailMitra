"""Pydantic schemas for chat API and admin chat logs."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class QuickReply(BaseModel):
    """Clickable quick-reply suggestion chip."""

    label: str
    payload: str


class ChatRequest(BaseModel):
    """Incoming user chat message payload."""

    session_id: UUID
    message: str = Field(..., min_length=1, max_length=500)
    channel: Literal["web", "whatsapp", "telegram", "sms"] = "web"
    language_hint: str | None = None

    @field_validator("message")
    @classmethod
    def _must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("message must not be empty or whitespace")
        return stripped


class ChatReply(BaseModel):
    """Structured chatbot reply returned by POST /api/v1/chat."""

    text: str
    quick_replies: list[QuickReply] = Field(default_factory=list)
    card: dict[str, Any] | None = None
    session_id: str
    intent: str
    confidence: float
    language: str
    script: Literal["Latn", "Deva"] = "Latn"
    code_mixed: bool = False
    data_age_seconds: int | None = None
    used_llm: bool = False


class LanguagePreferenceRequest(BaseModel):
    """Explicit user language preference for a session."""

    language: Literal["en", "hi", "hi-Latn", "mr", "mr-Latn"]


class ChatLogOut(BaseModel):
    """Serialized chat log entry for admin review."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    channel: str
    language: str
    reply_language: str = "en"
    code_mixed: bool = False
    user_message: str
    bot_response: str
    intent: str | None = None
    confidence: float | None = None
    latency_ms: int | None = None
    used_llm: bool = False
    created_at: datetime


class PaginatedChatLogs(BaseModel):
    """Paginated admin chat log response."""

    items: list[ChatLogOut]
    total: int
    page: int
    page_size: int
