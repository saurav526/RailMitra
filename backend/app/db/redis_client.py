"""Async Redis client with connection pooling and graceful degradation."""

from redis.asyncio import ConnectionPool, Redis

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_redis_pool: ConnectionPool | None = None
_redis_client: Redis | None = None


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
        return bool(await client.ping())
    except Exception as exc:
        logger.warning("Redis ping failed: %s", exc)
        return False
