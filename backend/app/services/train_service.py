"""Train lookup, fuzzy/alias search, route retrieval, live status, and station board service."""

from datetime import date, timedelta
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.config import get_settings
from app.models.route import Route
from app.models.station import Station
from app.models.train import Train, TrainAlias
from app.providers.base import ProviderError, TrainNotFound
from app.providers.provider_factory import ProviderChain
from app.schemas.station import StationBoardItem, StationBoardOut
from app.schemas.train import (
    RouteStopOut,
    RunningStatusDetail,
    TrainBetweenItem,
    TrainLocationOut,
    TrainOut,
    TrainRouteOut,
    TrainSearchMatch,
)
from app.services.cache_service import CacheService, CacheState, status_cache_key
from app.services.eta_service import recompute_downstream_etas
from app.services.location_service import estimate_train_location
from app.services.station_service import get_station_by_code, search_stations
from app.utils.time_utils import now_ist, resolve_running_start_date, runs_on_stop_date


class TrainNotFoundError(Exception):
    """Raised when a train number does not exist."""


class StationNotFoundError(Exception):
    """Raised when a station code does not exist."""


class LiveDataUnavailableError(Exception):
    """Raised when all live data providers fail and no stale cache exists."""

try:
    from rapidfuzz import fuzz as _rf_fuzz
except ImportError:  # pragma: no cover - fallback when rapidfuzz is not installed
    _rf_fuzz = None


def _fuzzy_score(query: str, candidate: str) -> float:
    """Compute a 0..100 similarity score between query and candidate."""
    q = query.strip().lower()
    c = candidate.strip().lower()
    if not q or not c:
        return 0.0
    if q == c:
        return 100.0
    if _rf_fuzz is not None:
        return float(_rf_fuzz.WRatio(q, c))
    return round(SequenceMatcher(None, q, c).ratio() * 100.0, 2)


async def get_train_by_number(db: AsyncSession, number: str) -> Train | None:
    """Fetch a train by its 5-digit number."""
    normalized = number.strip().zfill(5)
    return await db.get(Train, normalized)


async def search_trains(
    db: AsyncSession,
    query: str,
    limit: int = 5,
    min_score: float = 45.0,
) -> list[TrainSearchMatch]:
    """Search trains by number, name (EN/HI), or alias using fuzzy matching."""
    q = query.strip()
    if not q:
        return []

    trains = (await db.scalars(select(Train))).all()
    aliases = (await db.scalars(select(TrainAlias))).all()
    trains_by_num = {t.number: t for t in trains}

    best_by_num: dict[str, tuple[float, str]] = {}

    def _update(num: str, score: float, matched_on: str) -> None:
        prev = best_by_num.get(num)
        if prev is None or score > prev[0]:
            best_by_num[num] = (score, matched_on)

    q_num = q.zfill(5) if q.isdigit() else q
    q_lower = q.lower()

    for trn in trains:
        if trn.number == q_num:
            _update(trn.number, 100.0, f"number:{trn.number}")
            continue
        for field_name, val in (("name", trn.name), ("name_hi", trn.name_hi)):
            if val:
                score = _fuzzy_score(q_lower, val)
                if score >= min_score:
                    _update(trn.number, score, f"{field_name}:{val}")

    for al in aliases:
        if al.train_number not in trains_by_num:
            continue
        if al.alias == q_lower:
            _update(al.train_number, 100.0, f"alias:{al.alias}")
        else:
            score = _fuzzy_score(q_lower, al.alias)
            if score >= min_score:
                _update(al.train_number, score, f"alias:{al.alias}")

    ranked = sorted(best_by_num.items(), key=lambda item: (-item[1][0], item[0]))[:limit]
    return [
        TrainSearchMatch(
            train=TrainOut.model_validate(trains_by_num[num]),
            score=round(score, 2),
            matched_on=matched_on,
        )
        for num, (score, matched_on) in ranked
    ]


async def list_trains(
    db: AsyncSession,
    limit: int = 200,
    offset: int = 0,
) -> list[TrainOut]:
    """Return all trains ordered by train number."""
    stmt = select(Train).order_by(Train.number).offset(offset).limit(limit)
    rows = (await db.scalars(stmt)).all()
    return [TrainOut.model_validate(t) for t in rows]


async def get_train_route(db: AsyncSession, number: str) -> TrainRouteOut | None:
    """Return a train and its ordered list of stops with station names."""
    train = await get_train_by_number(db, number)
    if train is None:
        return None

    stmt = (
        select(Route, Station.name, Station.is_junction)
        .join(Station, Route.station_code == Station.code)
        .where(Route.train_number == train.number)
        .order_by(Route.stop_sequence)
    )
    rows = (await db.execute(stmt)).all()
    stops = [
        RouteStopOut(
            stop_sequence=route.stop_sequence,
            station_code=route.station_code,
            station_name=station_name,
            is_junction=bool(is_junction),
            arrival_time=route.arrival_time,
            departure_time=route.departure_time,
            day_offset=route.day_offset,
            distance_km=route.distance_km,
            halt_minutes=route.halt_minutes,
            default_platform=route.default_platform,
        )
        for route, station_name, is_junction in rows
    ]
    return TrainRouteOut(train=TrainOut.model_validate(train), stops=stops)


async def _resolve_station_code(db: AsyncSession, query: str) -> str | None:
    """Resolve a station code, alias, or fuzzy name to a canonical station code."""
    direct = await get_station_by_code(db, query)
    if direct is not None:
        return direct.code
    matches = await search_stations(db, query, limit=1, min_score=65.0)
    if matches:
        return matches[0].station.code
    return None


async def get_trains_between(
    db: AsyncSession,
    from_query: str,
    to_query: str,
    travel_date: date | None = None,
) -> list[TrainBetweenItem]:
    """Find trains running from `from_query` to `to_query`, optionally filtered by travel_date."""
    from_code = await _resolve_station_code(db, from_query)
    to_code = await _resolve_station_code(db, to_query)
    if not from_code or not to_code or from_code == to_code:
        return []

    r_from = aliased(Route)
    r_to = aliased(Route)
    stmt = (
        select(Train, r_from, r_to)
        .join(r_from, Train.number == r_from.train_number)
        .join(r_to, Train.number == r_to.train_number)
        .where(
            r_from.station_code == from_code,
            r_to.station_code == to_code,
            r_from.stop_sequence < r_to.stop_sequence,
        )
        .order_by(r_from.departure_time, Train.number)
    )
    rows = (await db.execute(stmt)).all()

    results: list[TrainBetweenItem] = []
    for train, stop_from, stop_to in rows:
        if travel_date is not None and not runs_on_stop_date(
            train.runs_on, travel_date, stop_from.day_offset
        ):
            continue
        results.append(
            TrainBetweenItem(
                train=TrainOut.model_validate(train),
                from_station_code=from_code,
                to_station_code=to_code,
                departure_time=stop_from.departure_time,
                arrival_time=stop_to.arrival_time,
                departure_day_offset=stop_from.day_offset,
                arrival_day_offset=stop_to.day_offset,
                distance_km=round(stop_to.distance_km - stop_from.distance_km, 2),
            )
        )
    return results


async def resolve_train_start_date(
    db: AsyncSession, train_no: str, target_date: date | None = None
) -> date:
    """Resolve the origin start_date for a train, validating the train exists."""
    num = train_no.strip().zfill(5)
    train = await get_train_by_number(db, num)
    if train is None:
        raise TrainNotFoundError(f"Train '{num}' not found")

    if target_date is not None:
        return target_date

    stmt = (
        select(Route)
        .where(Route.train_number == num)
        .order_by(Route.stop_sequence)
    )
    stops = (await db.scalars(stmt)).all()
    if not stops:
        return now_ist().date()

    first_dep = stops[0].departure_time or stops[0].arrival_time
    last_arr = stops[-1].arrival_time or stops[-1].departure_time
    if first_dep is None or last_arr is None:
        return now_ist().date()

    return resolve_running_start_date(
        train.runs_on,
        first_dep,
        last_arr,
        stops[-1].day_offset,
    )


async def get_live_status_service(
    db: AsyncSession,
    cache: CacheService,
    chain: ProviderChain,
    train_no: str,
    target_date: date | None = None,
) -> tuple[RunningStatusDetail, CacheState, int]:
    """Fetch live train status via Redis cache, single-flight provider chain, and ETA service."""
    num = train_no.strip().zfill(5)
    start_date = await resolve_train_start_date(db, num, target_date)
    await cache.record_train_query(num)

    cached, state, age = await cache.get_status_or_stale(num, start_date)
    if state == "HIT" and cached is not None:
        return cached, "HIT", age or 0

    lock_key = status_cache_key(num, start_date)
    async with cache.single_flight(lock_key):
        # Double-check primary cache after acquiring single-flight lock
        fresh = await cache.get_status(num, start_date)
        if fresh is not None:
            return fresh, "HIT", 0

        try:
            detail = await chain.get_live_status(num, start_date)
            settings = get_settings()
            detail = recompute_downstream_etas(
                detail,
                max_recovery_per_section=settings.MAX_DELAY_RECOVERY_PER_SECTION,
            )
            await cache.set_status(detail)
            return detail, "MISS", 0
        except TrainNotFound as exc:
            raise TrainNotFoundError(str(exc)) from exc
        except ProviderError as exc:
            if cached is not None and state == "STALE":
                cached.is_stale = True
                return cached, "STALE", age or 0
            raise LiveDataUnavailableError(
                f"Live data unavailable for train {num}: {exc}"
            ) from exc


async def get_train_location_service(
    db: AsyncSession,
    cache: CacheService,
    chain: ProviderChain,
    train_no: str,
    target_date: date | None = None,
) -> TrainLocationOut:
    """Compute interpolated or exact-station coordinates for a train."""
    detail, _, _ = await get_live_status_service(db, cache, chain, train_no, target_date)
    codes = [s.station_code for s in detail.stations]
    coords: dict[str, tuple[float, float]] = {}
    if codes:
        rows = (await db.scalars(select(Station).where(Station.code.in_(codes)))).all()
        coords = {
            s.code: (s.latitude, s.longitude)
            for s in rows
            if s.latitude is not None and s.longitude is not None
        }
    return estimate_train_location(detail, coords)


async def get_station_board_service(
    db: AsyncSession,
    cache: CacheService,
    chain: ProviderChain,
    station_code: str,
    hours: int = 2,
) -> StationBoardOut:
    """Build a live arrival/departure board for `station_code` from cached statuses."""
    station = await get_station_by_code(db, station_code)
    if station is None:
        raise StationNotFoundError(f"Station '{station_code}' not found")

    statuses = await cache.get_all_cached_statuses()
    if not statuses:
        # Warm cache for trains passing through this station if worker hasn't run yet
        train_nums = (
            await db.scalars(
                select(Route.train_number).where(Route.station_code == station.code).distinct()
            )
        ).all()
        for t_no in train_nums:
            try:
                detail, _, _ = await get_live_status_service(db, cache, chain, t_no)
                statuses.append(detail)
            except (TrainNotFoundError, LiveDataUnavailableError):
                continue

    now = now_ist()
    window_start = now - timedelta(minutes=30)
    window_end = now + timedelta(hours=hours)

    items: list[StationBoardItem] = []
    for st in statuses:
        if st.status == "cancelled":
            continue
        for ev in st.stations:
            if ev.station_code != station.code:
                continue
            ref_time = ev.expected_arrival or ev.expected_departure or ev.scheduled_arrival or ev.scheduled_departure
            if ref_time is not None and window_start <= ref_time <= window_end:
                items.append(
                    StationBoardItem(
                        train_no=st.train_no,
                        train_name=st.train_name,
                        status=st.status,
                        scheduled_arrival=ev.scheduled_arrival,
                        expected_arrival=ev.expected_arrival,
                        scheduled_departure=ev.scheduled_departure,
                        expected_departure=ev.expected_departure,
                        delay_minutes=ev.delay_minutes,
                        platform=ev.platform,
                        has_departed=ev.has_departed,
                    )
                )

    items.sort(
        key=lambda x: (
            x.expected_arrival or x.expected_departure or x.scheduled_arrival or x.scheduled_departure or now
        )
    )
    return StationBoardOut(
        station_code=station.code,
        station_name=station.name,
        window_hours=hours,
        generated_at=now,
        trains=items,
    )
