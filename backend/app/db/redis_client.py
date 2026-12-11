"""Async Redis client with connection pooling and graceful degradation."""

import time

from redis.asyncio import ConnectionPool, Redis

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_redis_pool: ConnectionPool | None = None
_redis_client: Redis | None = None
_redis_down_until: float = 0.0
_REDIS_COOLDOWN_SECONDS: float = 30.0


def is_redis_available() -> bool:
    """Return False while in cooldown after a Redis connection failure."""
    return time.monotonic() >= _redis_down_until


def mark_redis_unavailable(exc: Exception | None = None) -> None:
    """Enter cooldown so requests skip repeated DNS/TCP timeouts when Redis is down."""
    global _redis_down_until
    now = time.monotonic()
    first_trip = now >= _redis_down_until
    _redis_down_until = now + _REDIS_COOLDOWN_SECONDS
    if first_trip and exc is not None:
        logger.warning(
            "Redis unavailable (%s); using in-memory fallback for %.0fs.",
            exc,
            _REDIS_COOLDOWN_SECONDS,
        )


def reset_redis_availability() -> None:
    """Clear the Redis cooldown (e.g. after a successful ping or in tests)."""
    global _redis_down_until
    _redis_down_until = 0.0


def get_redis_client() -> Redis:
    """Return a shared async Redis client backed by a connection pool."""
    global _redis_pool, _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_pool = ConnectionPool.from_url(
            settings.REDIS_URL,
            max_connections=20,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=0.3,
            socket_timeout=0.5,
            retry_on_timeout=False,
        )
        _redis_client = Redis(connection_pool=_redis_pool)
    return _redis_client


async def close_redis_client() -> None:
    """Close the shared Redis client and pool if initialized."""
    global _redis_pool, _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
    if _redis_pool is not None:
        await _redis_pool.disconnect()
        _redis_pool = None


async def check_redis_connection() -> bool:
    """Return True if Redis responds to PING."""
    try:
        client = get_redis_client()
        ok = bool(await client.ping())
        if ok:
            reset_redis_availability()
        return ok
    except Exception as exc:
        mark_redis_unavailable(exc)
        return False
