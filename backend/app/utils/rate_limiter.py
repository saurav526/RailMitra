"""Redis-backed sliding window rate limiter with graceful degradation."""

import time
import uuid

from fastapi import HTTPException, Request, status

from app.config import get_settings
from app.db.redis_client import get_redis_client, is_redis_available, mark_redis_unavailable
from app.utils.logger import get_logger

logger = get_logger(__name__)


async def check_rate_limit(
    key: str,
    max_requests: int | None = None,
    window_seconds: int | None = None,
) -> tuple[bool, int]:
    """Check and record a request in a Redis sorted-set sliding window.

    Returns (allowed, remaining). Degrades gracefully (allows) if Redis is unavailable.
    """
    settings = get_settings()
    limit = max_requests if max_requests is not None else settings.RATE_LIMIT_REQUESTS
    window = window_seconds if window_seconds is not None else settings.RATE_LIMIT_WINDOW_SECONDS

    now_ms = int(time.time() * 1000)
    window_start_ms = now_ms - window * 1000
    redis_key = f"ratelimit:{key}"

    if not is_redis_available():
        return True, limit

    try:
        client = get_redis_client()
        pipe = client.pipeline()
        pipe.zremrangebyscore(redis_key, 0, window_start_ms)
        pipe.zcard(redis_key)
        _, current_count = await pipe.execute()

        if int(current_count) >= limit:
            return False, 0

        member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
        pipe2 = client.pipeline()
        pipe2.zadd(redis_key, {member: now_ms})
        pipe2.expire(redis_key, window + 1)
        await pipe2.execute()
        return True, max(0, limit - int(current_count) - 1)
    except Exception as exc:
        mark_redis_unavailable(exc)
        return True, limit


async def rate_limit_dependency(request: Request) -> None:
    """FastAPI dependency enforcing per-client-IP sliding window rate limits."""
    client_ip = request.client.host if request.client else "unknown"
    allowed, _ = await check_rate_limit(f"ip:{client_ip}")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please try again shortly.",
        )
