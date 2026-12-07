"""Integration tests for Phase 3 live status, location, station board, admin, and worker."""

from __future__ import annotations

import asyncio
import importlib
import sys
from collections.abc import AsyncGenerator
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.trains import get_cache_service, get_chain
from app.db.session import Base, get_db
from app.main import app
from app.models.route import Route
from app.models.train import Train
from app.providers.mock_provider import MockLiveDataProvider, MockTrainSpec, _orm_to_spec
from app.providers.provider_factory import ProviderChain
from app.services.cache_service import CacheService
from app.utils.time_utils import IST
from workers.poll_live_status import run_poll_batch

REPO_ROOT = Path(__file__).resolve().parents[3]
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

load_mod = importlib.import_module("05_load_to_db")


class _SyncAsAsyncSession:
    def __init__(self, sync_session: Session) -> None:
        self._s = sync_session

    async def get(self, entity: Any, ident: Any) -> Any:
        return self._s.get(entity, ident)

    async def scalar(self, stmt: Any) -> Any:
        return self._s.scalar(stmt)

    async def scalars(self, stmt: Any) -> Any:
        return self._s.scalars(stmt)

    async def execute(self, stmt: Any) -> Any:
        return self._s.execute(stmt)


class _MemPipeline:
    def __init__(self, store: dict[str, str], sets: dict[str, set[str]]) -> None:
        self._store = store
        self._sets = sets
        self._ops: list[tuple] = []

    def set(self, k: str, v: str, ex: int | None = None) -> "_MemPipeline":
        self._ops.append(("set", k, v))
        return self

    def sadd(self, k: str, v: str) -> "_MemPipeline":
        self._ops.append(("sadd", k, v))
        return self

    def expire(self, k: str, ttl: int) -> "_MemPipeline":
        return self

    async def execute(self) -> list[object]:
        for op in self._ops:
            if op[0] == "set":
                self._store[op[1]] = op[2]
            elif op[0] == "sadd":
                self._sets.setdefault(op[1], set()).add(op[2])
        return [True] * len(self._ops)


class _MemRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.sets: dict[str, set[str]] = {}
        self.zsets: dict[str, dict[str, float]] = {}
        self.counters: dict[str, int] = {}

    def pipeline(self) -> _MemPipeline:
        return _MemPipeline(self.store, self.sets)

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

    async def zadd(self, key: str, mapping: dict[str, float]) -> int:
        self.zsets.setdefault(key, {}).update(mapping)
        return len(mapping)

    async def zremrangebyscore(self, key: str, min_s: float, max_s: float) -> int:
        return 0

    async def zrevrange(self, key: str, start: int, end: int) -> list[str]:
        items = sorted(self.zsets.get(key, {}).items(), key=lambda x: -x[1])
        return [k for k, _ in items[start : end + 1]]

    async def smembers(self, key: str) -> set[str]:
        return set(self.sets.get(key, set()))


@pytest.fixture(scope="module")
def stack(tmp_path_factory: pytest.TempPathFactory):
    db_file = tmp_path_factory.mktemp("live_db") / "live.db"
    db_url = f"sqlite:///{db_file}"
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    load_mod.load_to_db(db_url=db_url)

    mem_redis = _MemRedis()
    cache = CacheService(redis_client=mem_redis)  # type: ignore[arg-type]

    async def _load_train(num: str) -> MockTrainSpec | None:
        with Session(engine) as s:
            stmt = (
                select(Train)
                .options(selectinload(Train.route_stops).selectinload(Route.station))
                .where(Train.number == num)
            )
            t = s.scalar(stmt)
            return _orm_to_spec(t) if t and t.route_stops else None

    async def _load_all() -> list[MockTrainSpec]:
        with Session(engine) as s:
            stmt = select(Train).options(selectinload(Train.route_stops).selectinload(Route.station))
            return [_orm_to_spec(t) for t in s.scalars(stmt).all() if t.route_stops]

    mock_provider = MockLiveDataProvider(
        train_loader=_load_train,
        running_list_loader=_load_all,
        now_fn=lambda: datetime(2026, 12, 3, 21, 0, tzinfo=IST),
    )
    chain = ProviderChain([mock_provider])

    async def _override_get_db() -> AsyncGenerator[_SyncAsAsyncSession, None]:
        with Session(engine) as session:
            yield _SyncAsAsyncSession(session)

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_cache_service] = lambda: cache
    app.dependency_overrides[get_chain] = lambda: chain

    yield TestClient(app), mem_redis, cache, chain, mock_provider

    app.dependency_overrides.clear()
    engine.dispose()


def test_status_miss_hit_and_stale_on_outage(stack) -> None:
    client, mem_redis, _, _, mock_provider = stack
    mock_provider.set_outage(False)

    with patch("app.utils.rate_limiter.check_rate_limit", new=AsyncMock(return_value=(True, 59))):
        # 1st call: MISS
        r1 = client.get("/api/v1/trains/12951/status", params={"date": "2026-12-03"})
        assert r1.status_code == 200
        assert r1.headers["X-Cache"] == "MISS"
        assert r1.headers["X-Data-Source"] == "mock"
        assert "stations" not in r1.json()

        # 2nd call: HIT with ?detail=true
        r2 = client.get(
            "/api/v1/trains/12951/status",
            params={"date": "2026-12-03", "detail": "true"},
        )
        assert r2.status_code == 200
        assert r2.headers["X-Cache"] == "HIT"
        assert len(r2.json()["stations"]) == 7

        # Simulate primary cache expiry + provider outage -> STALE served!
        del mem_redis.store["train:12951:2026-12-03"]
        mock_provider.set_outage(True)
        r3 = client.get("/api/v1/trains/12951/status", params={"date": "2026-12-03"})
        assert r3.status_code == 200
        assert r3.headers["X-Cache"] == "STALE"
        assert r3.json()["is_stale"] is True

        mock_provider.set_outage(False)


def test_location_board_health_and_errors(stack) -> None:
    client, _, cache, chain, _ = stack

    with patch("app.utils.rate_limiter.check_rate_limit", new=AsyncMock(return_value=(True, 59))):
        loc = client.get("/api/v1/trains/12951/location", params={"date": "2026-12-03"})
        assert loc.status_code == 200
        assert loc.json()["mode"] in ("interpolated", "exact_station")

        board = client.get("/api/v1/stations/PUNE/board", params={"hours": 24})
        assert board.status_code == 200
        assert board.json()["station_code"] == "PUNE"

        not_found = client.get("/api/v1/trains/99999/status")
        assert not_found.status_code == 404
        assert not_found.json()["error"]["code"] == "NOT_FOUND"

    # Rate limited -> 429
    with patch("app.utils.rate_limiter.check_rate_limit", new=AsyncMock(return_value=(False, 0))):
        rl = client.get("/api/v1/trains/12951/status")
        assert rl.status_code == 429
        assert rl.json()["error"]["code"] == "RATE_LIMITED"

    # Providers health
    ph = client.get("/api/v1/providers/health")
    assert ph.status_code == 200
    assert ph.json()["providers"][0]["name"] == "mock"

    # Admin disabled by default -> 403
    adm_off = client.post("/api/v1/admin/mock/force-delay", params={"train_no": "12951", "minutes": 25})
    assert adm_off.status_code == 403

    # Worker batch run populates cache
    summary = asyncio.run(run_poll_batch(chain=chain, cache=cache))
    assert summary["trains_polled"] >= 20
    assert summary["succeeded"] >= 20
    assert summary["failed"] == 0
