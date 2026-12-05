"""Station lookup and fuzzy/alias search service."""

from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.station import Station, StationAlias
from app.schemas.station import StationOut, StationSearchMatch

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


async def list_stations(
    db: AsyncSession,
    junctions_only: bool = False,
    limit: int = 500,
    offset: int = 0,
) -> list[StationOut]:
    """Return all stations (or junctions only) ordered by station code."""
    stmt = select(Station)
    if junctions_only:
        stmt = stmt.where(Station.is_junction.is_(True))
    stmt = stmt.order_by(Station.code).offset(offset).limit(limit)
    rows = (await db.scalars(stmt)).all()
    return [StationOut.model_validate(s) for s in rows]


async def get_station_by_code(db: AsyncSession, code: str) -> Station | None:
    """Fetch a station by its uppercase station code (or exact alias fallback)."""
    normalized = code.strip().upper()
    station = await db.get(Station, normalized)
    if station is not None:
        return station

    alias_stmt = select(StationAlias).where(StationAlias.alias == code.strip().lower())
    alias_row = await db.scalar(alias_stmt)
    if alias_row is not None:
        return await db.get(Station, alias_row.station_code)
    return None


async def search_stations(
    db: AsyncSession,
    query: str,
    limit: int = 5,
    min_score: float = 45.0,
) -> list[StationSearchMatch]:
    """Search stations by code, name (EN/HI/MR), or alias using fuzzy matching."""
    q = query.strip()
    if not q:
        return []

    stations = (await db.scalars(select(Station))).all()
    aliases = (await db.scalars(select(StationAlias))).all()
    stations_by_code = {s.code: s for s in stations}

    best_by_code: dict[str, tuple[float, str]] = {}

    def _update(code: str, score: float, matched_on: str) -> None:
        prev = best_by_code.get(code)
        if prev is None or score > prev[0]:
            best_by_code[code] = (score, matched_on)

    q_upper = q.upper()
    q_lower = q.lower()

    for stn in stations:
        if stn.code == q_upper:
            _update(stn.code, 100.0, f"code:{stn.code}")
            continue
        for field_name, val in (
            ("name", stn.name),
            ("name_hi", stn.name_hi),
            ("name_mr", stn.name_mr),
        ):
            if val:
                score = _fuzzy_score(q_lower, val)
                if score >= min_score:
                    _update(stn.code, score, f"{field_name}:{val}")

    for al in aliases:
        if al.station_code not in stations_by_code:
            continue
        if al.alias == q_lower:
            _update(al.station_code, 100.0, f"alias:{al.alias}")
        else:
            score = _fuzzy_score(q_lower, al.alias)
            if score >= min_score:
                _update(al.station_code, score, f"alias:{al.alias}")

    ranked = sorted(best_by_code.items(), key=lambda item: (-item[1][0], item[0]))[:limit]
    return [
        StationSearchMatch(
            station=StationOut.model_validate(stations_by_code[code]),
            score=round(score, 2),
            matched_on=matched_on,
        )
        for code, (score, matched_on) in ranked
    ]
