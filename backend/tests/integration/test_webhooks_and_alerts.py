"""Integration tests for Telegram/WhatsApp webhooks, HMAC verification, windowing, and alerts."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import importlib
import json
import sys
from collections.abc import AsyncGenerator
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, selectinload

from app.api.v1.chat import get_chat_engine
from app.api.v1.trains import get_cache_service, get_chain
from app.api.v1.webhooks import get_telegram_channel, get_whatsapp_channel
from app.channels.base import OutgoingMessage
from app.channels.telegram import TelegramChannel
from app.channels.whatsapp import WhatsAppChannel
from app.chatbot.dialogue.state_manager import StateManager
from app.chatbot.engine import ChatEngine
from app.db.session import Base, get_db
from app.main import app
from app.models.route import Route
from app.models.train import Train
from app.providers.mock_provider import MockLiveDataProvider, MockTrainSpec, _orm_to_spec
from app.providers.provider_factory import ProviderChain
from app.services.cache_service import CacheService
from app.services.notification_service import NotificationService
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

    async def flush(self) -> None:
        self._s.flush()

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
        return 1

    async def zadd(self, key: str, mapping: dict[str, float]) -> int:
        return len(mapping)

    async def zremrangebyscore(self, key: str, min_s: float, max_s: float) -> int:
        return 0

    async def zrevrange(self, key: str, start: int, end: int) -> list[str]:
        return []

    async def smembers(self, key: str) -> set[str]:
        return set(self.sets.get(key, set()))


@pytest.fixture(scope="module")
def ch_stack(tmp_path_factory: pytest.TempPathFactory):
    db_file = tmp_path_factory.mktemp("ch_db") / "ch.db"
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
    mock_provider.force_delay("12951", 35)
    chain = ProviderChain([mock_provider])
    chat_engine = ChatEngine(state_manager=StateManager(redis_client=mem_redis))

    tg = TelegramChannel(mock_mode=True)
    tg.webhook_secret = "tg-secret"
    wa = WhatsAppChannel(mock_mode=True, redis_client=mem_redis)
    wa.app_secret = "wa-secret"

    async def _override_get_db() -> AsyncGenerator[_SyncAsAsyncSession, None]:
        with Session(engine) as session:
            yield _SyncAsAsyncSession(session)

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_cache_service] = lambda: cache
    app.dependency_overrides[get_chain] = lambda: chain
    app.dependency_overrides[get_chat_engine] = lambda: chat_engine
    app.dependency_overrides[get_telegram_channel] = lambda: tg
    app.dependency_overrides[get_whatsapp_channel] = lambda: wa

    yield TestClient(app), engine, mem_redis, cache, chain, tg, wa

    app.dependency_overrides.clear()
    engine.dispose()


def test_telegram_webhook_security_idempotency_and_commands(ch_stack) -> None:
    client, _, mem_redis, _, _, tg, _ = ch_stack

    with patch("app.api.v1.webhooks.get_redis_client", return_value=mem_redis):
        # Invalid secret -> 403
        bad = client.post("/api/v1/webhooks/telegram", json={"update_id": 1}, headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"})
        assert bad.status_code == 403

        # Valid /start
        r_start = client.post(
            "/api/v1/webhooks/telegram",
            json={"update_id": 101, "message": {"chat": {"id": 9001}, "text": "/start"}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "tg-secret"},
        )
        assert r_start.status_code == 200 and r_start.json()["status"] == "ok"

        # Duplicate update_id -> ignored as duplicate
        r_dup = client.post(
            "/api/v1/webhooks/telegram",
            json={"update_id": 101, "message": {"chat": {"id": 9001}, "text": "/start"}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "tg-secret"},
        )
        assert r_dup.json()["status"] == "duplicate"

        # Unsupported sticker -> polite decline
        r_stk = client.post(
            "/api/v1/webhooks/telegram",
            json={"update_id": 102, "message": {"chat": {"id": 9001}, "sticker": {"file_id": "x"}}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "tg-secret"},
        )
        assert r_stk.status_code == 200
        assert "type your question" in tg.sent_messages[-1]["text"]

        # /track 12951 -> subscribes
        client.post(
            "/api/v1/webhooks/telegram",
            json={"update_id": 103, "message": {"chat": {"id": 9001}, "text": "/track 12951"}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "tg-secret"},
        )
        assert "Subscribed" in tg.sent_messages[-1]["text"]


def test_whatsapp_webhook_hmac_window_and_alerts_dedup(ch_stack, monkeypatch) -> None:
    client, db_engine, mem_redis, cache, chain, tg, wa = ch_stack
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify-me")
    from app.config import get_settings

    get_settings.cache_clear()

    # GET verification handshake
    assert client.get("/api/v1/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "123"}).status_code == 403
    ok_get = client.get("/api/v1/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me", "hub.challenge": "999"})
    assert ok_get.status_code == 200 and ok_get.text == "999"

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {"id": "wamid.1", "from": "919876543210", "type": "text", "text": {"body": "Where is 12951 now?"}}
                            ]
                        }
                    }
                ]
            }
        ]
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = "sha256=" + hmac.new(b"wa-secret", raw, hashlib.sha256).hexdigest()

    with patch("app.api.v1.webhooks.get_redis_client", return_value=mem_redis):
        bad_post = client.post("/api/v1/webhooks/whatsapp", content=raw, headers={"X-Hub-Signature-256": "sha256=deadbeef"})
        assert bad_post.status_code == 403

        ok_post = client.post("/api/v1/webhooks/whatsapp", content=raw, headers={"X-Hub-Signature-256": sig})
        assert ok_post.status_code == 200 and ok_post.json()["status"] == "accepted"

    # Windowing check: outside window uses template
    asyncio.run(wa.send("919999999999", OutgoingMessage(text="hi", template_name="train_delay_alert", template_params=["12951", "Rajdhani", "35", "Surat", "7:40 PM"], language="en")))
    assert wa.sent_messages[-1]["type"] == "template"

    # Proactive alert deduplication
    notif = NotificationService(redis_client=mem_redis)
    with Session(db_engine) as s:
        async_db = _SyncAsAsyncSession(s)
        summary1 = asyncio.run(notif.evaluate_and_send_alerts(async_db, cache, chain, {"telegram": tg, "whatsapp": wa}))  # type: ignore[arg-type]
        assert summary1["sent"] >= 1
        summary2 = asyncio.run(notif.evaluate_and_send_alerts(async_db, cache, chain, {"telegram": tg, "whatsapp": wa}))  # type: ignore[arg-type]
        assert summary2["sent"] == 0 and summary2["deduped"] >= 1

    get_settings.cache_clear()
