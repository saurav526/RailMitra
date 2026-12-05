"""Unit tests for ETA recomputation service."""

from datetime import date, datetime, timedelta

from app.schemas.train import RunningStatusDetail, StationEvent, StationRef
from app.services.eta_service import recompute_downstream_etas
from app.utils.time_utils import IST


def _base_detail(delay_minutes: int) -> RunningStatusDetail:
    t0 = datetime(2026, 12, 3, 17, 0, tzinfo=IST)
    return RunningStatusDetail(
        train_no="12951",
        train_name="Mumbai Rajdhani",
        start_date=date(2026, 12, 3),
        status="running",
        last_crossed_station=StationRef(code="BCT", name="Mumbai Central"),
        last_crossed_at=t0 + timedelta(minutes=delay_minutes),
        delay_minutes=delay_minutes,
        next_station=StationRef(code="ST", name="Surat"),
        next_station_eta=t0 + timedelta(hours=2, minutes=43 + delay_minutes),
        next_station_scheduled=t0 + timedelta(hours=2, minutes=43),
        expected_platform="1",
        distance_covered_km=50.0,
        distance_remaining_km=1334.0,
        progress_percent=3.6,
        last_updated=t0,
        data_source="mock",
        stations=[
            StationEvent(
                station_code="BCT",
                scheduled_departure=t0,
                expected_departure=t0 + timedelta(minutes=delay_minutes),
                delay_minutes=delay_minutes,
                has_departed=True,
                halt_minutes=0,
            ),
            StationEvent(
                station_code="ST",
                scheduled_arrival=t0 + timedelta(hours=2, minutes=43),
                scheduled_departure=t0 + timedelta(hours=2, minutes=48),
                halt_minutes=5,  # can recover up to 3 min (5 - 2)
                has_departed=False,
            ),
            StationEvent(
                station_code="BRC",
                scheduled_arrival=t0 + timedelta(hours=4, minutes=6),
                scheduled_departure=t0 + timedelta(hours=4, minutes=16),
                halt_minutes=10,  # can recover up to 8 min (10 - 2)
                has_departed=False,
            ),
        ],
    )


def test_halt_recovery_reduces_downstream_delay() -> None:
    detail = _base_detail(delay_minutes=20)
    updated = recompute_downstream_etas(detail, max_recovery_per_section=10)

    # Departed station untouched
    assert updated.stations[0].has_departed is True
    # Surat arrives +20m late, recovers 3m at 5m halt -> departs +17m late
    st = updated.stations[1]
    assert st.expected_arrival == st.scheduled_arrival + timedelta(minutes=20)
    assert st.expected_departure == st.scheduled_departure + timedelta(minutes=17)

    # Vadodara arrives +17m late, recovers 8m at 10m halt -> departs +9m late
    brc = updated.stations[2]
    assert brc.expected_arrival == brc.scheduled_arrival + timedelta(minutes=17)
    assert brc.expected_departure == brc.scheduled_departure + timedelta(minutes=9)


def test_negative_delay_allows_early_arrival_when_genuinely_early() -> None:
    detail = _base_detail(delay_minutes=-4)
    updated = recompute_downstream_etas(detail)
    st = updated.stations[1]
    assert st.expected_arrival == st.scheduled_arrival - timedelta(minutes=4)
    assert st.expected_departure == st.scheduled_departure - timedelta(minutes=4)


def test_non_negative_delay_never_produces_earlier_than_scheduled() -> None:
    detail = _base_detail(delay_minutes=3)
    updated = recompute_downstream_etas(detail, max_recovery_per_section=10)
    for ev in updated.stations[1:]:
        if ev.scheduled_arrival and ev.expected_arrival:
            assert ev.expected_arrival >= ev.scheduled_arrival
        if ev.scheduled_departure and ev.expected_departure:
            assert ev.expected_departure >= ev.scheduled_departure
