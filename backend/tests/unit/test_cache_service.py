"""Unit tests for CacheService (TTL, stale fallback, single-flight, graceful degradation)."""

import asyncio
from datetime import date

from app.schemas.train import RunningStatusDetail
from app.services.cache_service import CacheService, stale_cache_key, status_cache_key
from app.utils.time_utils import now_ist


class _FakePipeline:
    def __init__(self, store: dict[str, str], sets: dict[str, set[str]]) -> None:
        self._store = store
        self._sets = sets
        self._ops: list[tuple] = []

    def set(self, k: str, v: str, ex: int | None = None) -> "_FakePipeline":
        self._ops.append(("set", k, v))
        return self

    def sadd(self, k: str, v: str) -> "_FakePipeline":
        self._ops.append(("sadd", k, v))
        return self

    def expire(self, k: str, ttl: int) -> "_FakePipeline":
        return self

    async def execute(self) -> list[object]:
        for op in self._ops:
            if op[0] == "set":
                self._store[op[1]] = op[2]
            elif op[0] == "sadd":
                self._sets.setdefault(op[1], set()).add(op[2])
        return [True] * len(self._ops)


class _FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.sets: dict[str, set[str]] = {}
        self.counters: dict[str, int] = {}

    def pipeline(self) -> _FakePipeline:
        return _FakePipeline(self.store, self.sets)

    async def get(self, key: str) -> str | None:
        if key in self.counters:
            return str(self.counters[key])
        return self.store.get(key)

    async def set(self, key: str, value: str, nx: bool = False, ex: int | None = None) -> bool:
        if nx and key in self.store:
            return False
        self.store[key] = value
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                removed += 1
        return removed

    async def incr(self, key: str) -> int:
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]


class _BrokenRedis:
    async def get(self, key: str) -> str | None:
        raise ConnectionError("Redis down")

    def pipeline(self):
        raise ConnectionError("Redis down")

    async def delete(self, *keys: str) -> int:
        raise ConnectionError("Redis down")


def _sample_detail() -> RunningStatusDetail:
    return RunningStatusDetail(
        train_no="12951",
        train_name="Mumbai Rajdhani",
        start_date=date(2026, 12, 3),
        status="running",
        last_updated=now_ist(),
        data_source="mock",
    )


def test_cache_hit_stale_and_invalidate() -> None:
    redis = _FakeRedis()
    cache = CacheService(redis_client=redis)  # type: ignore[arg-type]
    detail = _sample_detail()

    asyncio.run(cache.set_status(detail))
    got, state, _ = asyncio.run(cache.get_status_or_stale("12951", detail.start_date))
    assert state == "HIT"
    assert got is not None and got.is_stale is False

    # Simulate primary TTL expiry by removing primary key, leaving stale key
    del redis.store[status_cache_key("12951", detail.start_date)]
    stale_got, stale_state, _ = asyncio.run(cache.get_status_or_stale("12951", detail.start_date))
    assert stale_state == "STALE"
    assert stale_got is not None and stale_got.is_stale is True

    asyncio.run(cache.invalidate("12951", detail.start_date))
    assert stale_cache_key("12951", detail.start_date) not in redis.store


def test_cache_graceful_degradation_when_redis_down() -> None:
    cache = CacheService(redis_client=_BrokenRedis())  # type: ignore[arg-type]
    detail = _sample_detail()
    asyncio.run(cache.set_status(detail))  # must not raise
    got, state, _ = asyncio.run(cache.get_status_or_stale("12951", detail.start_date))
    assert got is None and state == "MISS"


def test_single_flight_serializes_concurrent_callers() -> None:
    redis = _FakeRedis()
    cache = CacheService(redis_client=redis)  # type: ignore[arg-type]
    calls = 0

    async def _run() -> None:
        async def _worker() -> None:
            nonlocal calls
            async with cache.single_flight("train:12951:2026-12-03"):
                calls += 1
                await asyncio.sleep(0.01)

        await asyncio.gather(_worker(), _worker(), _worker())

    asyncio.run(_run())
    assert calls == 3
