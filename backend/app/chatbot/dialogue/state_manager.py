"""Per-session Redis-backed dialogue state manager with in-memory fallback."""

from datetime import date
from typing import Any

from pydantic import BaseModel, Field

from app.config import get_settings
from app.db.redis_client import get_redis_client, is_redis_available, mark_redis_unavailable
from app.utils.logger import get_logger

logger = get_logger(__name__)


class CandidateOption(BaseModel):
    """Disambiguation option stored in dialogue state."""

    key: str
    label: str


class DialogueState(BaseModel):
    """Multi-turn conversation state per session."""

    session_id: str
    last_train: str | None = None
    last_station: str | None = None
    last_from_station: str | None = None
    last_to_station: str | None = None
    last_date: date | None = None
    last_intent: str | None = None
    pending_slot: str | None = None
    pending_candidates: list[CandidateOption] = Field(default_factory=list)
    turn_count: int = 0
    consecutive_failures: int = 0
    recent_turns: list[dict[str, str]] = Field(default_factory=list)
    preferred_language: str | None = None
    last_detected_language: str | None = None
    pending_switch_language: str | None = None
    pending_switch_count: int = 0


class StateManager:
    """Loads and persists DialogueState in Redis (TTL 30 min) with memory fallback."""

    def __init__(self, redis_client: Any | None = None) -> None:
        self._redis = redis_client
        self._mem_store: dict[str, str] = {}

    def _key(self, session_id: str) -> str:
        return f"dialogue:{session_id}"

    async def load(self, session_id: str) -> DialogueState:
        """Load session state or return a fresh DialogueState."""
        key = self._key(session_id)
        if self._redis is None and not is_redis_available():
            if key in self._mem_store:
                return DialogueState.model_validate_json(self._mem_store[key])
            return DialogueState(session_id=session_id)
        try:
            client = self._redis if self._redis is not None else get_redis_client()
            raw = await client.get(key)
            if raw:
                return DialogueState.model_validate_json(raw)
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            logger.debug("Dialogue state Redis load fallback: %s", exc)
            if key in self._mem_store:
                return DialogueState.model_validate_json(self._mem_store[key])
        return DialogueState(session_id=session_id)

    async def save(self, state: DialogueState) -> None:
        """Persist session state with configured TTL."""
        key = self._key(state.session_id)
        payload = state.model_dump_json()
        if self._redis is None and not is_redis_available():
            self._mem_store[key] = payload
            return
        ttl = get_settings().DIALOGUE_STATE_TTL_SECONDS
        try:
            client = self._redis if self._redis is not None else get_redis_client()
            await client.set(key, payload, ex=ttl)
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            logger.debug("Dialogue state Redis save fallback: %s", exc)
            self._mem_store[key] = payload
