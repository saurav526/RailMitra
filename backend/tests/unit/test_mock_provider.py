"""Unit tests for MockLiveDataProvider determinism, time progression, and scenarios."""

import asyncio
from datetime import date, datetime, time

from app.providers.base import ProviderUnavailable
from app.providers.mock_provider import MockLiveDataProvider, MockStopSpec, MockTrainSpec
from app.utils.time_utils import IST


def _sample_overnight_spec() -> MockTrainSpec:
    return MockTrainSpec(
        number="12951",
        name="Mumbai Rajdhani Express",
        runs_on="1111111",
        stops=[
            MockStopSpec(1, "BCT", "Mumbai Central", None, time(17, 0), 0, 0.0, 0, "1"),
            MockStopSpec(2, "ST", "Surat", time(19, 43), time(19, 48), 0, 263.0, 5, "1"),
            MockStopSpec(3, "RTM", "Ratlam Junction", time(0, 25), time(0, 28), 1, 653.0, 3, "4"),
            MockStopSpec(4, "NDLS", "New Delhi", time(8, 32), None, 1, 1384.0, 0, "3"),
        ],
    )


def _sample_2day_spec() -> MockTrainSpec:
    return MockTrainSpec(
        number="12627",
        name="Karnataka Express",
        runs_on="1111111",
        stops=[
            MockStopSpec(1, "SBC", "KSR Bengaluru", None, time(19, 20), 0, 0.0, 0, "1"),
            MockStopSpec(2, "BPL", "Bhopal Junction", time(22, 20), time(22, 30), 1, 1694.0, 10, "1"),
            MockStopSpec(3, "NDLS", "New Delhi", time(9, 0), None, 2, 2395.0, 0, "5"),
        ],
    )


def _make_provider(spec: MockTrainSpec, sim_time: datetime) -> MockLiveDataProvider:
    async def _loader(num: str) -> MockTrainSpec | None:
        return spec if num == spec.number else None

    async def _all_loader() -> list[MockTrainSpec]:
        return [spec]

    return MockLiveDataProvider(
        train_loader=_loader,
        running_list_loader=_all_loader,
        now_fn=lambda: sim_time,
    )


def test_determinism_for_same_seed() -> None:
    spec = _sample_overnight_spec()
    sim_time = datetime(2026, 12, 3, 21, 0, tzinfo=IST)
    p1 = _make_provider(spec, sim_time)
    p2 = _make_provider(spec, sim_time)

    r1 = asyncio.run(p1.get_live_status("12951", date(2026, 12, 3)))
    r2 = asyncio.run(p2.get_live_status("12951", date(2026, 12, 3)))

    assert r1.delay_minutes == r2.delay_minutes
    assert r1.status == r2.status
    assert r1.distance_covered_km == r2.distance_covered_km
    assert [s.delay_minutes for s in r1.stations] == [s.delay_minutes for s in r2.stations]


def test_not_started_running_and_terminated_states() -> None:
    spec = _sample_overnight_spec()
    start = date(2026, 12, 3)

    # Before departure
    p_before = _make_provider(spec, datetime(2026, 12, 3, 14, 0, tzinfo=IST))
    p_before.force_delay("12951", 0)
    res_before = asyncio.run(p_before.get_live_status("12951", start))
    assert res_before.status == "not_started"
    assert res_before.progress_percent == 0.0

    # Midnight crossing (after RTM at 00:28 on Dec 4)
    p_mid = _make_provider(spec, datetime(2026, 12, 4, 2, 0, tzinfo=IST))
    p_mid.force_delay("12951", 10)
    res_mid = asyncio.run(p_mid.get_live_status("12951", start))
    assert res_mid.status == "running"
    assert res_mid.last_crossed_station is not None
    assert res_mid.last_crossed_station.code == "RTM"
    assert res_mid.next_station is not None
    assert res_mid.next_station.code == "NDLS"

    # After arrival
    p_after = _make_provider(spec, datetime(2026, 12, 4, 12, 0, tzinfo=IST))
    p_after.force_delay("12951", 0)
    res_after = asyncio.run(p_after.get_live_status("12951", start))
    assert res_after.status == "terminated"
    assert res_after.progress_percent == 100.0


def test_two_day_train_and_delay_bounds() -> None:
    spec = _sample_2day_spec()
    start = date(2026, 12, 2)
    p = _make_provider(spec, datetime(2026, 12, 4, 1, 0, tzinfo=IST))
    res = asyncio.run(p.get_live_status("12627", start))
    assert res.status == "running"
    assert res.last_crossed_station is not None
    assert res.last_crossed_station.code == "BPL"
    assert all(-5 <= ev.delay_minutes <= 180 for ev in res.stations)


def test_force_cancel_and_outage() -> None:
    spec = _sample_overnight_spec()
    p = _make_provider(spec, datetime(2026, 12, 3, 20, 0, tzinfo=IST))
    p.force_cancel("12951", True)
    cancelled = asyncio.run(p.get_live_status("12951", date(2026, 12, 3)))
    assert cancelled.status == "cancelled"

    p.set_outage(True)
    try:
        asyncio.run(p.get_live_status("12951", date(2026, 12, 3)))
        raise AssertionError("Expected ProviderUnavailable")
    except ProviderUnavailable:
        pass


def test_overnight_halt_arrival_occurs_on_prior_day() -> None:
    spec = MockTrainSpec(
        number="17411",
        name="Mahalaxmi Express",
        runs_on="1111111",
        stops=[
            MockStopSpec(1, "CSMT", "Mumbai CSMT", None, time(20, 20), 0, 0.0, 0, "12"),
            MockStopSpec(2, "PUNE", "Pune Junction", time(23, 55), time(0, 5), 1, 192.0, 10, "1"),
            MockStopSpec(3, "KOP", "Kolhapur", time(7, 20), None, 1, 518.0, 0, "1"),
        ],
    )
    start = date(2026, 12, 3)
    p = _make_provider(spec, datetime(2026, 12, 4, 1, 0, tzinfo=IST))
    p.force_delay("17411", 0)
    res = asyncio.run(p.get_live_status("17411", start))
    pune_ev = res.stations[1]
    assert pune_ev.scheduled_arrival is not None
    assert pune_ev.scheduled_departure is not None
    assert pune_ev.scheduled_arrival.date() == date(2026, 12, 3)
    assert pune_ev.scheduled_departure.date() == date(2026, 12, 4)
    assert pune_ev.scheduled_arrival < pune_ev.scheduled_departure
