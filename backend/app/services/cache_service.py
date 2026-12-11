"""Redis cache service for live train status with stale fallback and single-flight locking."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Any, Literal

from redis.asyncio import Redis

from app.config import get_settings
from app.db.redis_client import get_redis_client, is_redis_available, mark_redis_unavailable
from app.schemas.train import RunningStatusDetail
from app.utils.logger import get_logger
from app.utils.time_utils import now_ist

logger = get_logger(__name__)

CacheState = Literal["HIT", "STALE", "MISS"]


def status_cache_key(train_no: str, start_date: date) -> str:
    """Canonical primary Redis key: train:{train_no}:{start_date_iso}."""
    return f"train:{train_no.strip().zfill(5)}:{start_date.isoformat()}"


def stale_cache_key(train_no: str, start_date: date) -> str:
    """Longer-lived stale fallback Redis key."""
    return f"train:stale:{train_no.strip().zfill(5)}:{start_date.isoformat()}"


class CacheService:
    """Manages cached RunningStatusDetail payloads in Redis with graceful degradation."""

    def __init__(
        self,
        redis_client: Redis | None = None,
        ttl_seconds: int | None = None,
        stale_ttl_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        self._redis = redis_client
        self.ttl_seconds = ttl_seconds if ttl_seconds is not None else settings.LIVE_DATA_CACHE_TTL_SECONDS
        self.stale_ttl_seconds = (
            stale_ttl_seconds if stale_ttl_seconds is not None else settings.LIVE_DATA_STALE_TTL_SECONDS
        )
        self._local_locks: dict[str, asyncio.Lock] = {}
        self._mem_primary: dict[str, tuple[float, str]] = {}
        self._mem_stale: dict[str, tuple[float, str]] = {}
        self._mem_stats: dict[str, int] = {"hits": 0, "misses": 0}

    def _client(self) -> Redis:
        return self._redis if self._redis is not None else get_redis_client()

    def _use_memory(self) -> bool:
        return self._redis is None and not is_redis_available()

    def _mem_get(self, store: dict[str, tuple[float, str]], key: str) -> str | None:
        entry = store.get(key)
        if entry is None:
            return None
        expires_at, payload = entry
        if time.monotonic() >= expires_at:
            store.pop(key, None)
            return None
        return payload

    def _mem_set(self, detail: RunningStatusDetail) -> None:
        now = time.monotonic()
        payload = detail.model_dump_json()
        self._mem_primary[status_cache_key(detail.train_no, detail.start_date)] = (
            now + self.ttl_seconds,
            payload,
        )
        self._mem_stale[stale_cache_key(detail.train_no, detail.start_date)] = (
            now + self.stale_ttl_seconds,
            payload,
        )

    async def get_status(self, train_no: str, start_date: date) -> RunningStatusDetail | None:
        """Fetch fresh cached status, or None on miss/Redis error."""
        key = status_cache_key(train_no, start_date)
        if self._use_memory():
            raw = self._mem_get(self._mem_primary, key)
            if not raw:
                self._mem_stats["misses"] += 1
                return None
            self._mem_stats["hits"] += 1
            return RunningStatusDetail.model_validate_json(raw)
        try:
            raw = await self._client().get(key)
            if not raw:
                await self._incr_stat("misses")
                return None
            await self._incr_stat("hits")
            return RunningStatusDetail.model_validate_json(raw)
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            else:
                logger.warning("Cache get_status failed for %s: %s", key, exc)
            raw = self._mem_get(self._mem_primary, key)
            return RunningStatusDetail.model_validate_json(raw) if raw else None

    async def set_status(self, detail: RunningStatusDetail) -> None:
        """Store normalized status in primary cache and longer-lived stale fallback."""
        if self._use_memory():
            self._mem_set(detail)
            return
        key = status_cache_key(detail.train_no, detail.start_date)
        s_key = stale_cache_key(detail.train_no, detail.start_date)
        payload = detail.model_dump_json()
        try:
            client = self._client()
            pipe = client.pipeline()
            pipe.set(key, payload, ex=self.ttl_seconds)
            pipe.set(s_key, payload, ex=self.stale_ttl_seconds)
            pipe.sadd("trains:running", f"{detail.train_no}:{detail.start_date.isoformat()}")
            pipe.expire("trains:running", self.stale_ttl_seconds)
            await pipe.execute()
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
                self._mem_set(detail)
            else:
                logger.warning("Cache set_status failed for %s: %s", key, exc)

    async def get_status_or_stale(
        self, train_no: str, start_date: date
    ) -> tuple[RunningStatusDetail | None, CacheState, int | None]:
        """Return (detail, cache_state, age_seconds). Checks primary first, then stale copy."""
        key = status_cache_key(train_no, start_date)
        s_key = stale_cache_key(train_no, start_date)
        if self._use_memory():
            raw = self._mem_get(self._mem_primary, key)
            if raw:
                self._mem_stats["hits"] += 1
                detail = RunningStatusDetail.model_validate_json(raw)
                return detail, "HIT", _age_seconds(detail.last_updated)
            self._mem_stats["misses"] += 1
            stale_raw = self._mem_get(self._mem_stale, s_key)
            if stale_raw:
                detail = RunningStatusDetail.model_validate_json(stale_raw)
                detail.is_stale = True
                return detail, "STALE", _age_seconds(detail.last_updated)
            return None, "MISS", None
        try:
            client = self._client()
            raw = await client.get(key)
            if raw:
                await self._incr_stat("hits")
                detail = RunningStatusDetail.model_validate_json(raw)
                return detail, "HIT", _age_seconds(detail.last_updated)

            await self._incr_stat("misses")
            stale_raw = await client.get(s_key)
            if stale_raw:
                detail = RunningStatusDetail.model_validate_json(stale_raw)
                detail.is_stale = True
                return detail, "STALE", _age_seconds(detail.last_updated)
            return None, "MISS", None
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            else:
                logger.warning("Cache get_status_or_stale failed for %s: %s", key, exc)
            return None, "MISS", None

    async def invalidate(self, train_no: str, start_date: date) -> None:
        """Delete primary and stale cache entries for a train journey."""
        k1 = status_cache_key(train_no, start_date)
        k2 = stale_cache_key(train_no, start_date)
        self._mem_primary.pop(k1, None)
        self._mem_stale.pop(k2, None)
        if self._use_memory():
            return
        try:
            await self._client().delete(k1, k2)
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            else:
                logger.warning("Cache invalidate failed: %s", exc)

    @asynccontextmanager
    async def single_flight(self, key: str, lock_ttl_seconds: int = 10) -> AsyncIterator[None]:
        """Per-key lock to prevent cache stampedes across concurrent requests."""
        local_lock = self._local_locks.setdefault(key, asyncio.Lock())
        async with local_lock:
            lock_key = f"lock:{key}"
            acquired = False
            if not self._use_memory():
                try:
                    client = self._client()
                    for _ in range(20):
                        acquired = bool(await client.set(lock_key, "1", nx=True, ex=lock_ttl_seconds))
                        if acquired:
                            break
                        await asyncio.sleep(0.05)
                except Exception as exc:
                    if self._redis is None:
                        mark_redis_unavailable(exc)
            try:
                yield
            finally:
                if acquired:
                    try:
                        await self._client().delete(lock_key)
                    except Exception:
                        pass

    async def record_train_query(self, train_no: str) -> None:
        """Record a user query timestamp in Redis sorted set for priority polling."""
        if self._use_memory():
            return
        try:
            await self._client().zadd("trains:priority", {train_no.zfill(5): time.time()})
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            logger.debug("Could not record train priority: %s", exc)

    async def get_priority_trains(self, window_seconds: int = 900) -> list[str]:
        """Return train numbers queried within the last `window_seconds`."""
        if self._use_memory():
            return []
        cutoff = time.time() - window_seconds
        try:
            client = self._client()
            await client.zremrangebyscore("trains:priority", 0, cutoff)
            members = await client.zrevrange("trains:priority", 0, 50)
            return [str(m) for m in members]
        except Exception:
            return []

    async def get_all_cached_statuses(self) -> list[RunningStatusDetail]:
        """Read all currently active cached train statuses (for station boards)."""
        if self._use_memory():
            now = time.monotonic()
            results: list[RunningStatusDetail] = []
            for key, (exp, raw) in list(self._mem_primary.items()):
                if now < exp:
                    results.append(RunningStatusDetail.model_validate_json(raw))
            return results
        try:
            client = self._client()
            members = await client.smembers("trains:running")
            results: list[RunningStatusDetail] = []
            for item in members:
                if ":" not in item:
                    continue
                t_no, dt_str = item.split(":", 1)
                raw = await client.get(status_cache_key(t_no, date.fromisoformat(dt_str)))
                if not raw:
                    raw = await client.get(stale_cache_key(t_no, date.fromisoformat(dt_str)))
                if raw:
                    results.append(RunningStatusDetail.model_validate_json(raw))
            return results
        except Exception as exc:
            if self._redis is None:
                mark_redis_unavailable(exc)
            else:
                logger.warning("Failed to list cached statuses: %s", exc)
            return []

    async def get_cache_stats(self) -> dict[str, Any]:
        """Return cache hits, misses, and hit rate."""
        if self._use_memory():
            hits = self._mem_stats["hits"]
            misses = self._mem_stats["misses"]
            total = hits + misses
            hit_rate = round(hits / total, 4) if total > 0 else 0.0
            return {"hits": hits, "misses": misses, "hit_rate": hit_rate}
        try:
            client = self._client()
            hits = int(await client.get("cache:stats:hits") or 0)
            misses = int(await client.get("cache:stats:misses") or 0)
            total = hits + misses
            hit_rate = round(hits / total, 4) if total > 0 else 0.0
            return {"hits": hits, "misses": misses, "hit_rate": hit_rate}
        except Exception:
            return {"hits": 0, "misses": 0, "hit_rate": 0.0}

    async def _incr_stat(self, metric: str) -> None:
        try:
            await self._client().incr(f"cache:stats:{metric}")
        except Exception:
            pass


def _age_seconds(last_updated: datetime) -> int:
    delta = (now_ist() - last_updated).total_seconds()
    return max(0, int(delta))
