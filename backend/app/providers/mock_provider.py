"""Deterministic-per-seed mock live train data simulator."""

import hashlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.db.session import get_session_maker
from app.models.route import Route
from app.models.station import Station
from app.models.train import Train
from app.providers.base import LiveDataProvider, ProviderUnavailable, TrainNotFound
from app.schemas.train import RunningStatusDetail, StationEvent, StationRef
from app.utils.geo import haversine_km
from app.utils.logger import get_logger
from app.utils.time_utils import IST, now_ist, resolve_running_start_date, runs_on_date, to_ist_datetime

logger = get_logger(__name__)


@dataclass
class MockStopSpec:
    """Static stop specification used by the mock simulator."""

    stop_sequence: int
    station_code: str
    station_name: str
    arrival_time: time | None
    departure_time: time | None
    day_offset: int
    distance_km: float
    halt_minutes: int
    default_platform: str | None


@dataclass
class MockTrainSpec:
    """Static train specification used by the mock simulator."""

    number: str
    name: str
    runs_on: str
    stops: list[MockStopSpec]


TrainLoader = Callable[[str], Awaitable[MockTrainSpec | None]]
RunningListLoader = Callable[[], Awaitable[list[MockTrainSpec]]]


def _seed_int(key: str) -> int:
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


class MockLiveDataProvider(LiveDataProvider):
    """Deterministic simulator advancing trains along their scheduled routes in IST."""

    name = "mock"

    def __init__(
        self,
        train_loader: TrainLoader | None = None,
        running_list_loader: RunningListLoader | None = None,
        simulation_speed: float | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        settings = get_settings()
        self._train_loader = train_loader or self._load_train_from_db
        self._running_list_loader = running_list_loader or self._load_all_trains_from_db
        self._simulation_speed = (
            simulation_speed if simulation_speed is not None else settings.SIMULATION_SPEED
        )
        self._now_fn = now_fn
        self._real_anchor = now_ist()
        self._sim_anchor = datetime.combine(self._real_anchor.date(), time(0, 0), tzinfo=IST)

        # Scenario overrides (can be controlled via admin endpoints or tests)
        self._cancel_overrides: dict[str, bool] = {}
        self._forced_delays: dict[str, int] = {}
        self._outage_enabled: bool = settings.SIMULATION_FORCE_OUTAGE

    def current_sim_time(self) -> datetime:
        """Return current simulated IST time, scaled by SIMULATION_SPEED."""
        if self._now_fn is not None:
            return self._now_fn().astimezone(IST)
        real_now = now_ist()
        if self._simulation_speed == 1.0:
            return real_now
        elapsed = (real_now - self._real_anchor) * self._simulation_speed
        return self._sim_anchor + elapsed

    def force_cancel(self, train_no: str, enabled: bool = True) -> None:
        """Force a train's cancellation state (True/False)."""
        num = train_no.strip().zfill(5)
        self._cancel_overrides[num] = enabled

    def force_delay(self, train_no: str, minutes: int | None) -> None:
        """Force a specific delay in minutes for a train (or clear with None)."""
        num = train_no.strip().zfill(5)
        if minutes is None:
            self._forced_delays.pop(num, None)
        else:
            self._forced_delays[num] = minutes

    def set_outage(self, enabled: bool) -> None:
        """Toggle simulated provider outage."""
        self._outage_enabled = enabled

    async def _load_train_from_db(self, train_no: str) -> MockTrainSpec | None:
        session_maker = get_session_maker()
        async with session_maker() as session:
            stmt = (
                select(Train)
                .options(selectinload(Train.route_stops).selectinload(Route.station))
                .where(Train.number == train_no)
            )
            train = await session.scalar(stmt)
            if train is None:
                return None
            if train.route_stops:
                return _orm_to_spec(train)
            if not (train.source_code and train.destination_code):
                return None
            src = await session.get(Station, train.source_code)
            dst = await session.get(Station, train.destination_code)
            return _synthesize_spec(train, src, dst)

    async def _load_all_trains_from_db(self) -> list[MockTrainSpec]:
        session_maker = get_session_maker()
        async with session_maker() as session:
            stmt = select(Train).options(selectinload(Train.route_stops).selectinload(Route.station))
            trains = (await session.scalars(stmt)).all()
            return [_orm_to_spec(t) for t in trains if t.route_stops]

    def _compute_stop_delays(
        self, train_no: str, start_date: date, stops: list[MockStopSpec]
    ) -> list[int]:
        """Compute deterministic base delay (-5..+90) and realistic section-by-section drift."""
        if train_no in self._forced_delays:
            forced = self._forced_delays[train_no]
            return [forced for _ in stops]

        base_seed = _seed_int(f"{train_no}:{start_date.isoformat()}")
        base_delay = (base_seed % 96) - 5  # [-5, +90]

        delays: list[int] = [base_delay]
        cur_delay = base_delay
        for idx in range(1, len(stops)):
            prev_stop = stops[idx - 1]
            cur_stop = stops[idx]
            section_km = max(0.0, cur_stop.distance_km - prev_stop.distance_km)
            sec_seed = _seed_int(f"{train_no}:{start_date.isoformat()}:{cur_stop.stop_sequence}")

            # Drift grows slightly on longer sections; halts recover up to (halt - 2)
            raw_drift = (sec_seed % 9) - 2  # [-2, +6]
            if section_km > 200:
                raw_drift += 2
            recovery = min(max(0, prev_stop.halt_minutes - 2), 5)
            cur_delay = max(-5, min(180, cur_delay + raw_drift - recovery))
            delays.append(cur_delay)
        return delays

    def _is_cancelled(self, train_no: str, start_date: date) -> bool:
        if train_no in self._cancel_overrides:
            return self._cancel_overrides[train_no]
        # ~4% deterministic cancellation rate
        return (_seed_int(f"cancel:{train_no}:{start_date.isoformat()}") % 25) == 0

    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        if self._outage_enabled:
            raise ProviderUnavailable("Mock provider outage simulated")

        num = train_no.strip().zfill(5)
        spec = await self._train_loader(num)
        if spec is None or not spec.stops:
            raise TrainNotFound(f"Train '{num}' not found")

        sim_now = self.current_sim_time()
        stops = spec.stops
        total_distance = stops[-1].distance_km

        # Build scheduled times for every stop (overnight halts record day_offset on departure day)
        sched_arrs: list[datetime | None] = [
            to_ist_datetime(
                start_date,
                s.arrival_time,
                s.day_offset - 1
                if (
                    s.departure_time is not None
                    and s.departure_time < s.arrival_time
                    and s.day_offset > 0
                )
                else s.day_offset,
            )
            if s.arrival_time
            else None
            for s in stops
        ]
        sched_deps: list[datetime | None] = [
            to_ist_datetime(start_date, s.departure_time, s.day_offset)
            if s.departure_time
            else None
            for s in stops
        ]

        if self._is_cancelled(num, start_date):
            events = [
                StationEvent(
                    station_code=s.station_code,
                    station_name=s.station_name,
                    scheduled_arrival=sched_arrs[i],
                    expected_arrival=None,
                    scheduled_departure=sched_deps[i],
                    expected_departure=None,
                    delay_minutes=0,
                    platform=s.default_platform,
                    has_departed=False,
                    halt_minutes=s.halt_minutes,
                    distance_km=s.distance_km,
                )
                for i, s in enumerate(stops)
            ]
            return RunningStatusDetail(
                train_no=num,
                train_name=spec.name,
                start_date=start_date,
                status="cancelled",
                last_crossed_station=None,
                last_crossed_at=None,
                delay_minutes=0,
                next_station=StationRef(
                    code=stops[0].station_code, name=stops[0].station_name
                ),
                next_station_eta=None,
                next_station_scheduled=sched_deps[0],
                expected_platform=stops[0].default_platform,
                distance_covered_km=0.0,
                distance_remaining_km=total_distance,
                progress_percent=0.0,
                last_updated=sim_now,
                data_source=self.name,
                is_stale=False,
                stations=events,
            )

        delays = self._compute_stop_delays(num, start_date, stops)
        exp_arrs = [
            (sched_arrs[i] + timedelta(minutes=delays[i])) if sched_arrs[i] is not None else None
            for i in range(len(stops))
        ]
        exp_deps = [
            (sched_deps[i] + timedelta(minutes=delays[i])) if sched_deps[i] is not None else None
            for i in range(len(stops))
        ]

        first_dep = exp_deps[0] or exp_arrs[0]
        last_arr = exp_arrs[-1] or exp_deps[-1]

        events: list[StationEvent] = []
        last_departed_idx = -1
        for i, s in enumerate(stops):
            dep_ref = exp_deps[i] or exp_arrs[i]
            has_departed = bool(dep_ref is not None and sim_now >= dep_ref)
            if has_departed:
                last_departed_idx = i
            events.append(
                StationEvent(
                    station_code=s.station_code,
                    station_name=s.station_name,
                    scheduled_arrival=sched_arrs[i],
                    expected_arrival=exp_arrs[i],
                    scheduled_departure=sched_deps[i],
                    expected_departure=exp_deps[i],
                    delay_minutes=delays[i],
                    platform=s.default_platform,
                    has_departed=has_departed,
                    halt_minutes=s.halt_minutes,
                    distance_km=s.distance_km,
                )
            )

        if first_dep is not None and sim_now < first_dep:
            status = "not_started"
            last_stn = None
            last_at = None
            cur_delay = delays[0]
            next_idx = 0
            covered_km = 0.0
        elif last_arr is not None and sim_now >= last_arr:
            status = "terminated"
            last_stop = stops[-1]
            last_stn = StationRef(code=last_stop.station_code, name=last_stop.station_name)
            last_at = last_arr
            cur_delay = delays[-1]
            next_idx = None
            covered_km = total_distance
        else:
            status = "running"
            last_idx = max(0, last_departed_idx)
            last_stop = stops[last_idx]
            last_stn = StationRef(code=last_stop.station_code, name=last_stop.station_name)
            last_at = exp_deps[last_idx] or exp_arrs[last_idx]
            cur_delay = delays[last_idx]
            next_idx = min(last_idx + 1, len(stops) - 1) if last_idx + 1 < len(stops) else None

            # Estimate distance covered between last_idx and next_idx
            if next_idx is not None and last_at is not None:
                next_eta_dt = exp_arrs[next_idx] or exp_deps[next_idx]
                if next_eta_dt is not None and next_eta_dt > last_at:
                    frac = max(
                        0.0,
                        min(
                            1.0,
                            (sim_now - last_at).total_seconds()
                            / (next_eta_dt - last_at).total_seconds(),
                        ),
                    )
                else:
                    frac = 0.0
                seg_dist = stops[next_idx].distance_km - last_stop.distance_km
                covered_km = round(last_stop.distance_km + seg_dist * frac, 2)
            else:
                covered_km = last_stop.distance_km

        remaining_km = round(max(0.0, total_distance - covered_km), 2)
        if total_distance > 0:
            progress = round((covered_km / total_distance) * 100.0, 2)
        elif status == "terminated":
            progress = 100.0
        elif status == "running" and len(stops) > 1:
            progress = round((max(0, last_departed_idx) / (len(stops) - 1)) * 100.0, 2)
        else:
            progress = 0.0

        next_stn_ref: StationRef | None = None
        next_eta: datetime | None = None
        next_sched: datetime | None = None
        exp_platform: str | None = None
        if next_idx is not None:
            ns = stops[next_idx]
            next_stn_ref = StationRef(code=ns.station_code, name=ns.station_name)
            next_eta = exp_arrs[next_idx] or exp_deps[next_idx]
            next_sched = sched_arrs[next_idx] or sched_deps[next_idx]
            exp_platform = ns.default_platform

        return RunningStatusDetail(
            train_no=num,
            train_name=spec.name,
            start_date=start_date,
            status=status,
            last_crossed_station=last_stn,
            last_crossed_at=last_at,
            delay_minutes=cur_delay,
            next_station=next_stn_ref,
            next_station_eta=next_eta,
            next_station_scheduled=next_sched,
            expected_platform=exp_platform,
            distance_covered_km=covered_km,
            distance_remaining_km=remaining_km,
            progress_percent=progress,
            last_updated=sim_now,
            data_source=self.name,
            is_stale=False,
            stations=events,
        )

    async def get_running_trains(self) -> list[tuple[str, date]]:
        if self._outage_enabled:
            raise ProviderUnavailable("Mock provider outage simulated")

        sim_now = self.current_sim_time()
        specs = await self._running_list_loader()
        active: list[tuple[str, date]] = []
        for spec in specs:
            if not spec.stops:
                continue
            first_dep = spec.stops[0].departure_time or spec.stops[0].arrival_time
            last_arr = spec.stops[-1].arrival_time or spec.stops[-1].departure_time
            if first_dep is None or last_arr is None:
                continue
            start_dt = resolve_running_start_date(
                spec.runs_on,
                first_dep,
                last_arr,
                spec.stops[-1].day_offset,
                now=sim_now,
            )
            if runs_on_date(spec.runs_on, start_dt):
                active.append((spec.number, start_dt))
        return active

    async def health_check(self) -> bool:
        return not self._outage_enabled


def _orm_to_spec(train: Train) -> MockTrainSpec:
    ordered = sorted(train.route_stops, key=lambda r: r.stop_sequence)
    stops = [
        MockStopSpec(
            stop_sequence=r.stop_sequence,
            station_code=r.station_code,
            station_name=r.station.name if r.station else r.station_code,
            arrival_time=r.arrival_time,
            departure_time=r.departure_time,
            day_offset=r.day_offset,
            distance_km=r.distance_km,
            halt_minutes=r.halt_minutes,
            default_platform=r.default_platform,
        )
        for r in ordered
    ]
    return MockTrainSpec(
        number=train.number,
        name=train.name,
        runs_on=train.runs_on,
        stops=stops,
    )


def _synthesize_spec(
    train: Train, src: Station | None, dst: Station | None
) -> MockTrainSpec:
    """Build a 2-stop origin->destination spec when detailed route rows are absent."""
    dist_km = 400.0
    if (
        src is not None
        and dst is not None
        and src.latitude is not None
        and src.longitude is not None
        and dst.latitude is not None
        and dst.longitude is not None
    ):
        dist_km = max(50.0, round(haversine_km(src.latitude, src.longitude, dst.latitude, dst.longitude) * 1.15, 1))
    speed = train.avg_speed_kmph or 65.0
    duration_min = max(60, int(round((dist_km / speed) * 60)))
    dep_hour = 6 + (_seed_int(f"dep:{train.number}") % 12)
    dep_dt = datetime(2026, 1, 1, dep_hour, 0)
    arr_dt = dep_dt + timedelta(minutes=duration_min)
    day_offset = (arr_dt.date() - dep_dt.date()).days
    stops = [
        MockStopSpec(
            stop_sequence=1,
            station_code=train.source_code,
            station_name=src.name if src else train.source_code,
            arrival_time=None,
            departure_time=dep_dt.time(),
            day_offset=0,
            distance_km=0.0,
            halt_minutes=0,
            default_platform="1",
        ),
        MockStopSpec(
            stop_sequence=2,
            station_code=train.destination_code,
            station_name=dst.name if dst else train.destination_code,
            arrival_time=arr_dt.time(),
            departure_time=None,
            day_offset=day_offset,
            distance_km=dist_km,
            halt_minutes=0,
            default_platform="1",
        ),
    ]
    return MockTrainSpec(
        number=train.number,
        name=train.name,
        runs_on=train.runs_on,
        stops=stops,
    )
