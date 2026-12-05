"""Shared provider contract tests for MockLiveDataProvider and ThirdPartyProvider."""

import asyncio
from datetime import date, datetime, time

import httpx
import pytest

from app.providers.base import LiveDataProvider, TrainNotFound
from app.providers.mock_provider import MockLiveDataProvider, MockStopSpec, MockTrainSpec
from app.providers.thirdparty_provider import ThirdPartyProvider
from app.schemas.train import RunningStatusDetail
from app.utils.time_utils import IST


def _build_mock_provider() -> LiveDataProvider:
    spec = MockTrainSpec(
        number="12951",
        name="Mumbai Rajdhani Express",
        runs_on="1111111",
        stops=[
            MockStopSpec(1, "BCT", "Mumbai Central", None, time(17, 0), 0, 0.0, 0, "1"),
            MockStopSpec(2, "NDLS", "New Delhi", time(8, 32), None, 1, 1384.0, 0, "3"),
        ],
    )

    async def _loader(num: str) -> MockTrainSpec | None:
        return spec if num == "12951" else None

    async def _all_loader() -> list[MockTrainSpec]:
        return [spec]

    return MockLiveDataProvider(
        train_loader=_loader,
        running_list_loader=_all_loader,
        now_fn=lambda: datetime(2026, 12, 3, 21, 0, tzinfo=IST),
    )


def _build_thirdparty_provider() -> LiveDataProvider:
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/trains/running":
            return httpx.Response(
                200, json=[{"train_no": "12951", "start_date": "2026-12-03"}]
            )
        if request.url.path == "/trains/12951/status":
            return httpx.Response(
                200,
                json={
                    "train_no": "12951",
                    "train_name": "Mumbai Rajdhani Express",
                    "status": "running",
                    "last_crossed_station": {"code": "BCT", "name": "Mumbai Central"},
                    "next_station": {"code": "NDLS", "name": "New Delhi"},
                    "delay_minutes": 12,
                    "distance_covered_km": 400.0,
                    "distance_remaining_km": 984.0,
                    "progress_percent": 28.9,
                    "stations": [
                        {"station_code": "BCT", "station_name": "Mumbai Central", "has_departed": True},
                        {"station_code": "NDLS", "station_name": "New Delhi", "has_departed": False},
                    ],
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    return ThirdPartyProvider(
        base_url="https://api.example.test",
        api_key="test-key",
        backoff_base_seconds=0.0,
        client=client,
    )


@pytest.mark.parametrize("provider_factory", [_build_mock_provider, _build_thirdparty_provider])
def test_provider_contract(provider_factory) -> None:
    provider: LiveDataProvider = provider_factory()
    assert asyncio.run(provider.health_check()) is True

    running = asyncio.run(provider.get_running_trains())
    assert ("12951", date(2026, 12, 3)) in running

    detail = asyncio.run(provider.get_live_status("12951", date(2026, 12, 3)))
    assert isinstance(detail, RunningStatusDetail)
    assert detail.train_no == "12951"
    assert len(detail.stations) >= 2

    try:
        asyncio.run(provider.get_live_status("99999", date(2026, 12, 3)))
        raise AssertionError("Expected TrainNotFound")
    except TrainNotFound:
        pass
