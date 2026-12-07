"""Integration tests for multilingual chat, language stickiness, UTF-8 DB/Redis round-trip."""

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
from app.models.chat_log import ChatLog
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
def ml_stack(tmp_path_factory: pytest.TempPathFactory):
    db_file = tmp_path_factory.mktemp("ml_chat_db") / "ml_chat.db"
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

    yield TestClient(app), engine

    app.dependency_overrides.clear()
    engine.dispose()


def _post(client: TestClient, sid: str, msg: str) -> dict[str, Any]:
    with patch("app.api.v1.chat.check_rate_limit", new=AsyncMock(return_value=(True, 59))):
        resp = client.post("/api/v1/chat", json={"session_id": sid, "message": msg})
    assert resp.status_code == 200
    return resp.json()


def test_hindi_hinglish_marathi_multi_turn_and_utf8_roundtrip(ml_stack) -> None:
    client, db_engine = ml_stack

    # 1. Hindi Devanagari digits + follow-up + UTF-8 check
    s_hi = str(uuid.uuid4())
    r1 = _post(client, s_hi, "१२९५१ कहाँ है?")
    assert r1["language"] == "hi" and r1["script"] == "Deva"
    assert "12951" in r1["text"] and "मिनट" in r1["text"]

    r2 = _post(client, s_hi, "सूरत कब पहुँचेगी?")
    assert r2["language"] == "hi"
    assert "सूरत" in r2["text"]

    # Verify UTF-8 Devanagari persisted cleanly in ChatLog
    with Session(db_engine) as s:
        log = s.scalar(select(ChatLog).where(ChatLog.session_id == s_hi).order_by(ChatLog.id.asc()))
        assert log is not None
        assert "१२९५१" in log.user_message
        assert "मिनट" in log.bot_response

    # 2. Hinglish missing slot + follow-up
    s_hing = str(uuid.uuid4())
    r_ask = _post(client, s_hing, "kitni late hai")
    assert r_ask["language"] == "hi-Latn"
    r_ans = _post(client, s_hing, "12124")
    assert r_ans["language"] == "hi-Latn"
    assert "12124" in r_ans["text"]

    # 3. Marathi multi-turn + explicit language switch via PUT /sessions/{id}/language
    s_mr = str(uuid.uuid4())
    r_mr1 = _post(client, s_mr, "12951 आता कुठे आहे?")
    assert r_mr1["language"] == "mr" and r_mr1["script"] == "Deva"
    assert "मिनिटे" in r_mr1["text"] or "गाडी" in r_mr1["text"]

    r_mr2 = _post(client, s_mr, "पुणे ते नवी दिल्ली गाड्या दाखवा")
    assert r_mr2["intent"] == "trains_between"
    assert "गाड्या" in r_mr2["text"]

    # Explicit language override to English
    put_resp = client.put(f"/api/v1/sessions/{s_mr}/language", json={"language": "en"})
    assert put_resp.status_code == 200
    r_en = _post(client, s_mr, "12951 आता कुठे आहे?")
    assert r_en["language"] == "en" and r_en["script"] == "Latn"

    # Localized starter suggestions
    for lang in ("en", "hi", "mr", "hi-Latn"):
        sugg = client.get("/api/v1/chat/suggestions", params={"lang": lang})
        assert sugg.status_code == 200
        assert len(sugg.json()) == 4
