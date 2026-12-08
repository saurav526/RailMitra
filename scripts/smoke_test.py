"""Cross-platform end-to-end smoke test suite for RailMitra.

Usage:
  python scripts/smoke_test.py --in-process          # Run against in-process FastAPI + SQLite + mem Redis
  python scripts/smoke_test.py --base-url http://localhost:8000 --frontend-url http://localhost
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import hmac
import importlib
import json
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
for p in (str(BACKEND_DIR), str(PIPELINE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


class SmokeRunner:
    """Tracks PASS/FAIL results across all smoke checks."""

    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        tag = "PASS" if ok else "FAIL"
        suffix = f" ({detail})" if detail else ""
        print(f"[{tag}] {name}{suffix}")
        if ok:
            self.passed += 1
        else:
            self.failed += 1


def run_in_process() -> int:
    """Run all smoke checks in-process using TestClient, seeded SQLite, and in-memory Redis."""
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session, selectinload

    from app.api.v1.chat import get_chat_engine
    from app.api.v1.trains import get_cache_service, get_chain
    from app.api.v1.webhooks import get_telegram_channel, get_whatsapp_channel
    from app.channels.telegram import TelegramChannel
    from app.channels.whatsapp import WhatsAppChannel
    from app.chatbot.dialogue.state_manager import StateManager
    from app.chatbot.engine import ChatEngine
    from app.config import get_settings
    from app.db.session import Base, get_db
    from app.main import app
    from app.models.route import Route
    from app.models.train import Train
    from app.providers.mock_provider import MockLiveDataProvider, MockTrainSpec, _orm_to_spec
    from app.providers.provider_factory import ProviderChain
    from app.services.cache_service import CacheService
    from app.services.notification_service import NotificationService
    from app.utils.time_utils import IST
    from workers.poll_live_status import run_poll_batch

    load_mod = importlib.import_module("05_load_to_db")
    runner = SmokeRunner()

    class _SyncAsAsync:
        def __init__(self, s: Session) -> None:
            self._s = s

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

    class _MemPipe:
        def __init__(self, store: dict[str, str], sets: dict[str, set[str]]) -> None:
            self._store = store
            self._sets = sets
            self._ops: list[tuple] = []

        def set(self, k: str, v: str, ex: int | None = None) -> "_MemPipe":
            self._ops.append(("set", k, v))
            return self

        def sadd(self, k: str, v: str) -> "_MemPipe":
            self._ops.append(("sadd", k, v))
            return self

        def expire(self, k: str, ttl: int) -> "_MemPipe":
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

        def pipeline(self) -> _MemPipe:
            return _MemPipe(self.store, self.sets)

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

    with tempfile.TemporaryDirectory() as tmpdir:
        db_url = f"sqlite:///{Path(tmpdir) / 'smoke.db'}"
        db_engine = create_engine(db_url)
        Base.metadata.create_all(db_engine)
        load_mod.load_to_db(db_url=db_url)

        mem_redis = _MemRedis()
        cache = CacheService(redis_client=mem_redis)  # type: ignore[arg-type]

        async def _load_train(num: str) -> MockTrainSpec | None:
            with Session(db_engine) as s:
                t = s.scalar(
                    select(Train)
                    .options(selectinload(Train.route_stops).selectinload(Route.station))
                    .where(Train.number == num)
                )
                return _orm_to_spec(t) if t and t.route_stops else None

        async def _load_all() -> list[MockTrainSpec]:
            with Session(db_engine) as s:
                ts = s.scalars(
                    select(Train).options(selectinload(Train.route_stops).selectinload(Route.station))
                ).all()
                return [_orm_to_spec(t) for t in ts if t.route_stops]

        mock_provider = MockLiveDataProvider(
            train_loader=_load_train,
            running_list_loader=_load_all,
            now_fn=lambda: datetime(2026, 12, 3, 21, 0, tzinfo=IST),
        )
        mock_provider.force_cancel("12951", False)
        mock_provider.force_cancel("12627", False)
        mock_provider.force_delay("12951", 25)
        chain = ProviderChain([mock_provider])
        chat_engine = ChatEngine(state_manager=StateManager(redis_client=mem_redis))
        tg = TelegramChannel(mock_mode=True)
        tg.webhook_secret = "smoke-tg-secret"
        wa = WhatsAppChannel(mock_mode=True, redis_client=mem_redis)
        wa.app_secret = "smoke-wa-secret"

        async def _override_db():
            with Session(db_engine) as s:
                yield _SyncAsAsync(s)

        app.dependency_overrides[get_db] = _override_db
        app.dependency_overrides[get_cache_service] = lambda: cache
        app.dependency_overrides[get_chain] = lambda: chain
        app.dependency_overrides[get_chat_engine] = lambda: chat_engine
        app.dependency_overrides[get_telegram_channel] = lambda: tg
        app.dependency_overrides[get_whatsapp_channel] = lambda: wa

        client = TestClient(app)
        settings = get_settings()
        old_admin = settings.ADMIN_API_KEY
        old_verify = settings.WHATSAPP_VERIFY_TOKEN
        settings.ADMIN_API_KEY = "smoke-admin"
        settings.WHATSAPP_VERIFY_TOKEN = "smoke-verify"

        try:
            with (
                patch("app.api.v1.health.check_db_connection", new=AsyncMock(return_value=True)),
                patch("app.api.v1.health.check_redis_connection", new=AsyncMock(return_value=True)),
                patch("app.utils.rate_limiter.check_rate_limit", new=AsyncMock(return_value=(True, 59))),
                patch("app.api.v1.chat.check_rate_limit", new=AsyncMock(return_value=(True, 59))),
                patch("app.api.v1.webhooks.get_redis_client", return_value=mem_redis),
            ):
                # 1. Health & Ready
                runner.check("GET /api/v1/health", client.get("/api/v1/health").status_code == 200)
                runner.check("GET /api/v1/health/ready", client.get("/api/v1/health/ready").status_code == 200)

                # 2. Station search
                for q, exp_code in [("pune", "PUNE"), ("bombay", "CSMT"), ("पुणे", "PUNE")]:
                    r = client.get("/api/v1/stations/search", params={"q": q})
                    ok = r.status_code == 200 and len(r.json()) >= 1 and r.json()[0]["station"]["code"] == exp_code
                    runner.check(f"Station search '{q}' -> {exp_code}", ok)

                # 3. Train details, route, live status (overnight, multi-day, cancelled)
                runner.check("GET /trains/12951", client.get("/api/v1/trains/12951").status_code == 200)
                runner.check("GET /trains/12951/route", client.get("/api/v1/trains/12951/route").status_code == 200)
                r_overnight = client.get("/api/v1/trains/12951/status")
                r_multiday = client.get("/api/v1/trains/12627/status")
                client.post("/api/v1/admin/mock/force-cancel", params={"train_no": "12123", "enabled": "true"}, headers={"X-Admin-Key": "smoke-admin"})
                r_cancel = client.get("/api/v1/trains/12123/status")
                runner.check(
                    "Live status 3 trains (overnight, 2-day, cancelled)",
                    r_overnight.status_code == 200
                    and r_multiday.status_code == 200
                    and r_cancel.status_code == 200
                    and r_cancel.json()["status"] == "cancelled",
                )

                # 4. Chat: 10 EN + 10 Hinglish + 5 HI + 5 MR
                chat_cases = [
                    # 10 English
                    ("Where is 12951 now?", "live_status"),
                    ("How late is 12627?", "delay_info"),
                    ("When will 12951 reach Surat?", "arrival_time"),
                    ("When does 12124 depart from Pune?", "departure_time"),
                    ("Which platform will 12627 come at Pune?", "platform_info"),
                    ("Trains from Pune to Delhi tomorrow", "trains_between"),
                    ("Show schedule of 12951", "train_schedule"),
                    ("Check PNR 1234567890", "pnr_status"),
                    ("Is 12123 cancelled today?", "cancellations"),
                    ("hello", "greeting"),
                    # 10 Hinglish
                    ("12951 kahan hai abhi", "live_status"),
                    ("Mumbai Rajdhani kitni late hai?", "delay_info"),
                    ("12951 surat kab pahunchegi", "arrival_time"),
                    ("12124 pune se kab niklegi", "departure_time"),
                    ("12627 pune par kis platform par aayegi", "platform_info"),
                    ("pune se delhi ke liye trains batao", "trains_between"),
                    ("12951 ka pura timetable batao", "train_schedule"),
                    ("mera pnr 1234567890 check karo", "pnr_status"),
                    ("kya 12123 aaj cancel hai", "cancellations"),
                    ("shukriya", "thanks"),
                    # 5 Hindi
                    ("१२९५१ कहाँ है?", "live_status"),
                    ("12951 कितनी लेट है?", "delay_info"),
                    ("12951 सूरत कब पहुँचेगी?", "arrival_time"),
                    ("पुणे से नई दिल्ली के लिए ट्रेन बताओ", "trains_between"),
                    ("नमस्ते", "greeting"),
                    # 5 Marathi
                    ("12951 आता कुठे आहे?", "live_status"),
                    ("12951 किती उशिराने धावत आहे?", "delay_info"),
                    ("12951 सुरत ला कधी पोहोचेल?", "arrival_time"),
                    ("पुणे ते नवी दिल्ली गाड्या दाखवा", "trains_between"),
                    ("नमस्कार", "greeting"),
                ]
                chat_ok = 0
                for msg, exp_intent in chat_cases:
                    resp = client.post("/api/v1/chat", json={"session_id": str(uuid.uuid4()), "message": msg})
                    if resp.status_code == 200 and resp.json()["intent"] == exp_intent:
                        chat_ok += 1
                runner.check(f"30 multilingual chat queries ({chat_ok}/30)", chat_ok >= 28)

                # Follow-up & missing-slot
                sid_fu = str(uuid.uuid4())
                client.post("/api/v1/chat", json={"session_id": sid_fu, "message": "Where is 12951 now?"})
                fu_resp = client.post("/api/v1/chat", json={"session_id": sid_fu, "message": "and when will it reach Surat?"})
                runner.check("Follow-up conversation", fu_resp.status_code == 200 and "Surat" in fu_resp.json()["text"])

                sid_ms = str(uuid.uuid4())
                ask_r = client.post("/api/v1/chat", json={"session_id": sid_ms, "message": "live status"})
                ans_r = client.post("/api/v1/chat", json={"session_id": sid_ms, "message": "12627"})
                runner.check("Missing-slot conversation", "Which train" in ask_r.json()["text"] and "12627" in ans_r.json()["text"])

                # 5. Provider outage -> STALE
                for k in [k for k in mem_redis.store if k.startswith("train:12951:")]:
                    mem_redis.store.pop(k, None)
                mock_provider.set_outage(True)
                stale_r = client.get("/api/v1/trains/12951/status")
                runner.check("Outage serves X-Cache: STALE", stale_r.headers.get("X-Cache") == "STALE" and stale_r.json()["is_stale"] is True)
                mock_provider.set_outage(False)

                # 6. Worker poll batch populates cache
                poll_res = asyncio.run(run_poll_batch(chain=chain, cache=cache))
                runner.check("Worker poll populates Redis keys", poll_res["succeeded"] >= 20 and len(mem_redis.sets.get("trains:running", set())) >= 20)

                # 7. Telegram & WhatsApp webhooks + subscription -> alert -> STOP
                tg_r = client.post(
                    "/api/v1/webhooks/telegram",
                    json={"update_id": 5001, "message": {"chat": {"id": 777}, "text": "/track 12951"}},
                    headers={"X-Telegram-Bot-Api-Secret-Token": "smoke-tg-secret"},
                )
                runner.check("Telegram /track webhook", tg_r.status_code == 200 and "Subscribed" in tg.sent_messages[-1]["text"])

                wa_body = json.dumps({"entry": [{"changes": [{"value": {"messages": [{"id": "wamid.smoke1", "from": "919876543210", "type": "text", "text": {"body": "Where is 12951?"}}]}}]}]}).encode()
                wa_sig = "sha256=" + hmac.new(b"smoke-wa-secret", wa_body, hashlib.sha256).hexdigest()
                wa_r = client.post("/api/v1/webhooks/whatsapp", content=wa_body, headers={"X-Hub-Signature-256": wa_sig})
                runner.check("Signed WhatsApp webhook", wa_r.status_code == 200 and wa_r.json()["status"] == "accepted")

                notif = NotificationService(redis_client=mem_redis)
                with Session(db_engine) as s:
                    adb = _SyncAsAsync(s)
                    a1 = asyncio.run(notif.evaluate_and_send_alerts(adb, cache, chain, {"telegram": tg, "whatsapp": wa}))  # type: ignore[arg-type]
                    a2 = asyncio.run(notif.evaluate_and_send_alerts(adb, cache, chain, {"telegram": tg, "whatsapp": wa}))  # type: ignore[arg-type]
                runner.check("Alert fired once and deduplicated", a1["sent"] >= 1 and a2["sent"] == 0 and a2["deduped"] >= 1)

                tg_stop = client.post(
                    "/api/v1/webhooks/telegram",
                    json={"update_id": 5002, "message": {"chat": {"id": 777}, "text": "/stop"}},
                    headers={"X-Telegram-Bot-Api-Secret-Token": "smoke-tg-secret"},
                )
                runner.check("STOP honoured", tg_stop.status_code == 200 and "Unsubscribed" in tg.sent_messages[-1]["text"])

                # 8. Frontend build artifact check
                runner.check("Frontend dist/index.html built", (REPO_ROOT / "frontend" / "dist" / "index.html").exists())
        finally:
            settings.ADMIN_API_KEY = old_admin
            settings.WHATSAPP_VERIFY_TOKEN = old_verify
            app.dependency_overrides.clear()
            db_engine.dispose()

    print(f"\nSmoke Summary: {runner.passed} passed, {runner.failed} failed")
    return 0 if runner.failed == 0 else 1


def run_live(base_url: str, frontend_url: str) -> int:
    """Run smoke checks against a live Docker Compose / Nginx deployment."""
    import httpx

    runner = SmokeRunner()
    base = base_url.rstrip("/")
    front = frontend_url.rstrip("/")
    with httpx.Client(timeout=10.0) as client:
        runner.check("GET /api/v1/health", client.get(f"{base}/api/v1/health").status_code == 200)
        runner.check("GET /api/v1/health/ready", client.get(f"{base}/api/v1/health/ready").status_code == 200)
        runner.check("Station search 'pune'", client.get(f"{base}/api/v1/stations/search", params={"q": "pune"}).status_code == 200)
        runner.check("Train 12951 status", client.get(f"{base}/api/v1/trains/12951/status").status_code == 200)
        r_chat = client.post(f"{base}/api/v1/chat", json={"session_id": str(uuid.uuid4()), "message": "Where is 12951 now?"})
        runner.check("POST /api/v1/chat", r_chat.status_code == 200)
        runner.check("Frontend served by Nginx", client.get(f"{front}/").status_code == 200)
        runner.check("Nginx proxies /api", client.get(f"{front}/api/v1/health").status_code == 200)

    print(f"\nLive Smoke Summary: {runner.passed} passed, {runner.failed} failed")
    return 0 if runner.failed == 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="RailMitra end-to-end smoke test suite.")
    parser.add_argument("--in-process", action="store_true", help="Run against in-process FastAPI + SQLite")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Live backend base URL")
    parser.add_argument("--frontend-url", default="http://localhost", help="Live Nginx frontend URL")
    args = parser.parse_args()

    code = run_in_process() if args.in_process else run_live(args.base_url, args.frontend_url)
    sys.exit(code)


if __name__ == "__main__":
    main()
