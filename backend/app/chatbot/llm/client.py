"""Lazy, rate-limited, cached async Gemini LLM client scaffold.

Not used by any chat feature yet (Phase 4 wires NLU/fallback).
"""

import asyncio
import hashlib
from typing import Any, Literal

from app.config import get_settings
from app.db.redis_client import get_redis_client
from app.utils.logger import get_logger
from app.utils.rate_limiter import check_rate_limit

logger = get_logger(__name__)

LLMHealthState = Literal["disabled", "ok", "rate_limited", "error"]


class GeminiClient:
    """Async wrapper around google-genai with rate limiting, retries, and caching."""

    def __init__(self, sdk_client: Any | None = None) -> None:
        self._sdk_client = sdk_client

    def is_configured(self) -> bool:
        """Return True when LLM_ENABLED is true and key + model are provided."""
        settings = get_settings()
        return bool(settings.LLM_ENABLED and settings.GEMINI_API_KEY and settings.GEMINI_MODEL)

    def _get_client(self) -> Any:
        if self._sdk_client is None:
            from google import genai  # lazy import

            settings = get_settings()
            self._sdk_client = genai.Client(api_key=settings.GEMINI_API_KEY)
        return self._sdk_client

    async def generate(self, prompt: str, max_retries: int = 2) -> str | None:
        """Generate text from Gemini, returning None on disabled/rate-limit/error."""
        if not self.is_configured():
            return None

        settings = get_settings()
        prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        cache_key = f"llm:cache:{prompt_hash}"

        # 1. Check response cache
        try:
            cached = await get_redis_client().get(cache_key)
            if cached:
                return str(cached)
        except Exception:
            pass

        # 2. Enforce shared Redis rate limit
        allowed, _ = await check_rate_limit(
            "llm:gemini",
            max_requests=settings.LLM_MAX_REQUESTS_PER_MINUTE,
            window_seconds=60,
        )
        if not allowed:
            logger.warning("Gemini rate limit reached (max %d/min)", settings.LLM_MAX_REQUESTS_PER_MINUTE)
            return None

        # 3. Call SDK with timeout and exponential backoff on 429/5xx
        client = self._get_client()
        for attempt in range(max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=settings.GEMINI_MODEL,
                        contents=prompt,
                    ),
                    timeout=settings.LLM_TIMEOUT_SECONDS,
                )
                text = getattr(response, "text", None)
                if text:
                    try:
                        await get_redis_client().set(
                            cache_key, str(text), ex=settings.LLM_CACHE_TTL_SECONDS
                        )
                    except Exception:
                        pass
                    return str(text)
                return None
            except asyncio.TimeoutError:
                logger.warning("Gemini request timed out (attempt %d)", attempt + 1)
                if attempt < max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                return None
            except Exception as exc:
                msg = str(exc)
                is_transient = "429" in msg or "500" in msg or "503" in msg or "RESOURCE_EXHAUSTED" in msg
                logger.warning("Gemini request failed (attempt %d): %s", attempt + 1, type(exc).__name__)
                if is_transient and attempt < max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                return None
        return None

    async def health_status(self) -> LLMHealthState:
        """Return cached (5 min) LLM health status: disabled | ok | rate_limited | error."""
        if not self.is_configured():
            return "disabled"

        health_key = "llm:health"
        try:
            cached = await get_redis_client().get(health_key)
            if cached in ("disabled", "ok", "rate_limited", "error"):
                return cached  # type: ignore[return-value]
        except Exception:
            pass

        settings = get_settings()
        allowed, _ = await check_rate_limit(
            "llm:gemini",
            max_requests=settings.LLM_MAX_REQUESTS_PER_MINUTE,
            window_seconds=60,
        )
        if not allowed:
            return "rate_limited"

        state: LLMHealthState
        try:
            client = self._get_client()
            resp = await asyncio.wait_for(
                asyncio.to_thread(
                    client.models.generate_content,
                    model=settings.GEMINI_MODEL,
                    contents="ping",
                ),
                timeout=settings.LLM_TIMEOUT_SECONDS,
            )
            state = "ok" if getattr(resp, "text", None) is not None else "error"
        except Exception as exc:
            msg = str(exc)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                state = "rate_limited"
            else:
                state = "error"

        try:
            await get_redis_client().set(health_key, state, ex=300)
        except Exception:
            pass
        return state


_gemini_client: GeminiClient | None = None


def get_gemini_client() -> GeminiClient:
    """Return the shared GeminiClient singleton."""
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = GeminiClient()
    return _gemini_client
