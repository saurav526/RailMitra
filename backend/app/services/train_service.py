"""Train lookup, fuzzy/alias search, route retrieval, and trains-between-stations service."""

from datetime import date
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.route import Route
from app.models.station import Station
from app.models.train import Train, TrainAlias
from app.schemas.train import (
    RouteStopOut,
    TrainBetweenItem,
    TrainOut,
    TrainRouteOut,
    TrainSearchMatch,
)
from app.services.station_service import get_station_by_code, search_stations
from app.utils.time_utils import runs_on_stop_date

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


async def get_train_route(db: AsyncSession, number: str) -> TrainRouteOut | None:
    """Return a train and its ordered list of stops with station names."""
    train = await get_train_by_number(db, number)
    if train is None:
        return None

    stmt = (
        select(Route, Station.name)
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
            arrival_time=route.arrival_time,
            departure_time=route.departure_time,
            day_offset=route.day_offset,
            distance_km=route.distance_km,
            halt_minutes=route.halt_minutes,
            default_platform=route.default_platform,
        )
        for route, station_name in rows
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
