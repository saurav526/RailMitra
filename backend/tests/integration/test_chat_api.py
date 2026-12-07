"""Integration tests for POST /api/v1/chat and 10 scripted multi-turn dialogues."""

from __future__ import annotations

import importlib
import sys
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.chat import get_chat_engine
from app.api.v1.trains import get_cache_service, get_chain
from app.chatbot.dialogue.state_manager import StateManager
from app.chatbot.engine import ChatEngine
from app.db.session import Base, get_db
from app.main import app
from app.models.route import Route
from app.models.train import Train
from app.providers.mock_provider import MockLiveDataProvider, MockTrainSpec, _orm_to_spec
from app.providers.provider_factory import ProviderChain
from app.services.cache_service import CacheService
from app.utils.time_utils import IST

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

    def add(self, obj: Any) -> None:
        self._s.add(obj)

    async def commit(self) -> None:
        self._s.commit()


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
        return self.store.get(key)

    async def set(self, key: str, value: str, nx: bool = False, ex: int | None = None) -> bool:
        if nx and key in self.store:
            return False
        self.store[key] = value
        return True

    async def delete(self, *keys: str) -> int:
        return sum(1 for k in keys if self.store.pop(k, None) is not None)

    async def incr(self, key: str) -> int:
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]

    async def zadd(self, key: str, mapping: dict[str, float]) -> int:
        self.zsets.setdefault(key, {}).update(mapping)
        return len(mapping)

    async def zremrangebyscore(self, key: str, min_s: float, max_s: float) -> int:
        return 0

    async def zrevrange(self, key: str, start: int, end: int) -> list[str]:
        return []

    async def smembers(self, key: str) -> set[str]:
        return set(self.sets.get(key, set()))


@pytest.fixture(scope="module")
def chat_stack(tmp_path_factory: pytest.TempPathFactory):
    db_file = tmp_path_factory.mktemp("chat_db") / "chat.db"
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
    mock_provider.force_cancel("12951", False)
    mock_provider.force_cancel("12627", False)
    mock_provider.force_cancel("12124", False)
    chain = ProviderChain([mock_provider])
    chat_engine = ChatEngine(state_manager=StateManager(redis_client=mem_redis))

    async def _override_get_db() -> AsyncGenerator[_SyncAsAsyncSession, None]:
        with Session(engine) as session:
            yield _SyncAsAsyncSession(session)

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_cache_service] = lambda: cache
    app.dependency_overrides[get_chain] = lambda: chain
    app.dependency_overrides[get_chat_engine] = lambda: chat_engine

    yield TestClient(app), mem_redis, mock_provider

    app.dependency_overrides.clear()
    engine.dispose()


def _send(client: TestClient, session_id: str, message: str) -> dict[str, Any]:
    with patch("app.api.v1.chat.check_rate_limit", new=AsyncMock(return_value=(True, 59))):
        resp = client.post(
            "/api/v1/chat",
            json={"session_id": session_id, "message": message, "channel": "web"},
        )
    assert resp.status_code == 200
    return resp.json()


def test_ten_scripted_multi_turn_dialogues(chat_stack) -> None:
    client, mem_redis, mock_provider = chat_stack

    # 1. Simple live status
    s1 = str(uuid.uuid4())
    r1 = _send(client, s1, "Where is 12951 now?")
    assert r1["intent"] == "live_status"
    assert "12951" in r1["text"]
    assert r1["card"] is not None

    # 2. Follow-up reusing last_train ("and when will it reach Surat?")
    r2 = _send(client, s1, "and when will it reach Surat?")
    assert r2["intent"] == "arrival_time"
    assert "Surat" in r2["text"]

    # 3. Context switch with new explicit train number
    r3 = _send(client, s1, "Where is 12627?")
    assert r3["intent"] == "live_status"
    assert "12627" in r3["text"]

    # 4. Missing slot -> fill slot ("Where is the train?" -> "12124")
    s2 = str(uuid.uuid4())
    ask = _send(client, s2, "live status")
    assert "Which train" in ask["text"]
    filled = _send(client, s2, "12124")
    assert filled["intent"] == "live_status"
    assert "12124" in filled["text"]

    # 5. Disambiguation ("Where is shatabdi?" -> "1")
    s3 = str(uuid.uuid4())
    amb = _send(client, s3, "Where is shatabdi?")
    assert "multiple matching trains" in amb["text"]
    picked = _send(client, s3, "1")
    assert picked["intent"] == "live_status"
    assert "120" in picked["text"]

    # 6. Hinglish delay + "wahi train" follow-up
    s4 = str(uuid.uuid4())
    hing = _send(client, s4, "Mumbai Rajdhani kitni late hai?")
    assert hing["language"] == "hi-Latn"
    assert hing["intent"] == "delay_info"
    wahi = _send(client, s4, "Show schedule of wahi train")
    assert "12951" in wahi["text"]

    # 7. Trains between + date follow-up ("what about tomorrow?")
    s5 = str(uuid.uuid4())
    tb = _send(client, s5, "Trains from Pune to Delhi tomorrow")
    assert tb["intent"] == "trains_between"
    assert "PUNE" in tb["text"] and "NDLS" in tb["text"]
    tb2 = _send(client, s5, "today")
    assert tb2["intent"] == "trains_between"

    # 8. Correction ("no, I meant 12627")
    s6 = str(uuid.uuid4())
    _send(client, s6, "Where is 12951 now?")
    corr = _send(client, s6, "no, I meant 12627")
    assert "12627" in corr["text"]

    # 9. Cancelled train + stale cache on outage
    s7 = str(uuid.uuid4())
    mock_provider.force_cancel("12123", True)
    canc = _send(client, s7, "Where is 12123 now?")
    assert "CANCELLED" in canc["text"]
    mock_provider.force_cancel("12123", False)

    # Stale fallback on outage for 12951
    for k in [k for k in mem_redis.store if k.startswith("train:12951:")]:
        mem_redis.store.pop(k, None)
    mock_provider.set_outage(True)
    stale_reply = _send(client, str(uuid.uuid4()), "Where is 12951 now?")
    assert "cached" in stale_reply["text"].lower()
    mock_provider.set_outage(False)

    # 10. Consecutive fallback escalation + PNR masking + suggestions/metrics
    s8 = str(uuid.uuid4())
    fb1 = _send(client, s8, "asdfghjkl qwerty")
    assert fb1["intent"] == "fallback"
    fb2 = _send(client, s8, "zxcvbnm poiuyt")
    assert "Try one of these examples" in fb2["text"]

    pnr_reply = _send(client, str(uuid.uuid4()), "Check PNR 1234567890")
    assert pnr_reply["intent"] == "pnr_status"
    assert "1234567890" not in pnr_reply["text"]

    assert client.get("/api/v1/chat/suggestions").status_code == 200
    assert client.get("/api/v1/metrics").status_code == 200
