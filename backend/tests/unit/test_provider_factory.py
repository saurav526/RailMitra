"""Unit tests for ProviderChain fallback and CircuitBreaker state transitions."""

import asyncio
from datetime import date

from app.providers.base import LiveDataProvider, ProviderUnavailable, RateLimited
from app.providers.provider_factory import CircuitBreaker, ProviderChain
from app.schemas.train import RunningStatusDetail
from app.utils.time_utils import now_ist


class _FailingProvider(LiveDataProvider):
    def __init__(self, name: str, exc: Exception) -> None:
        self.name = name
        self._exc = exc
        self.calls = 0

    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        self.calls += 1
        raise self._exc

    async def get_running_trains(self) -> list[tuple[str, date]]:
        raise self._exc

    async def health_check(self) -> bool:
        return False


class _OkProvider(LiveDataProvider):
    name = "ok_mock"

    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        return RunningStatusDetail(
            train_no=train_no,
            train_name="Test Express",
            start_date=start_date,
            status="running",
            last_updated=now_ist(),
            data_source=self.name,
        )

    async def get_running_trains(self) -> list[tuple[str, date]]:
        return [("12951", date(2026, 12, 3))]

    async def health_check(self) -> bool:
        return True


def test_provider_chain_falls_back_on_rate_limit_and_opens_breaker() -> None:
    p1 = _FailingProvider("primary", RateLimited("429"))
    p2 = _OkProvider()
    chain = ProviderChain([p1, p2], failure_threshold=2, cooldown_seconds=60)

    # First 2 calls hit p1, fail, and fall back to p2
    r1 = asyncio.run(chain.get_live_status("12951", date(2026, 12, 3)))
    r2 = asyncio.run(chain.get_live_status("12951", date(2026, 12, 3)))
    assert r1.data_source == "ok_mock"
    assert r2.data_source == "ok_mock"
    assert p1.calls == 2
    assert chain.breakers["primary"].state == "open"

    # 3rd call skips p1 because circuit is open
    r3 = asyncio.run(chain.get_live_status("12951", date(2026, 12, 3)))
    assert r3.data_source == "ok_mock"
    assert p1.calls == 2


def test_circuit_breaker_open_half_open_close() -> None:
    cb = CircuitBreaker(failure_threshold=2, cooldown_seconds=0)
    assert cb.state == "closed"
    cb.record_failure()
    cb.record_failure()
    assert cb.state == "open"

    # With cooldown=0, allow_request transitions open -> half_open
    assert cb.allow_request() is True
    assert cb.state == "half_open"

    cb.record_success()
    assert cb.state == "closed"
    assert cb.consecutive_failures == 0
