"""Station lookup, fuzzy search, and live station board API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.trains import get_cache_service, get_chain
from app.db.session import get_db
from app.providers.provider_factory import ProviderChain
from app.schemas.station import StationBoardOut, StationOut, StationSearchMatch
from app.services.cache_service import CacheService
from app.services.station_service import get_station_by_code, list_stations, search_stations
from app.services.train_service import StationNotFoundError, get_station_board_service
from app.utils.rate_limiter import rate_limit_dependency

router = APIRouter(prefix="/stations", tags=["stations"])


@router.get("", response_model=list[StationOut], summary="List all stations and junctions")
async def list_stations_endpoint(
    junctions_only: bool = Query(False, description="Return only junction stations"),
    limit: int = Query(7000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[StationOut]:
    """Return all stations and junctions ordered by code."""
    return await list_stations(db, junctions_only=junctions_only, limit=limit, offset=offset)


@router.get("/search", response_model=list[StationSearchMatch], summary="Fuzzy search stations")
async def search_stations_endpoint(
    q: str = Query(..., min_length=1, description="Station code, name, or alias"),
    limit: int = Query(5, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
) -> list[StationSearchMatch]:
    """Search stations by code, name (EN/HI/MR), or alias."""
    return await search_stations(db, q, limit=limit)


@router.get(
    "/{code}/board",
    response_model=StationBoardOut,
    summary="Get live station arrival/departure board",
    dependencies=[Depends(rate_limit_dependency)],
)
async def get_station_board_endpoint(
    code: str,
    hours: int = Query(2, ge=1, le=24, description="Lookahead window in hours"),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache_service),
    chain: ProviderChain = Depends(get_chain),
) -> StationBoardOut:
    """Return upcoming and recently departed trains at a station."""
    try:
        return await get_station_board_service(db, cache, chain, code, hours=hours)
    except StationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{code}", response_model=StationOut, summary="Get station by code")
async def get_station_endpoint(
    code: str,
    db: AsyncSession = Depends(get_db),
) -> StationOut:
    """Return station metadata for a canonical code (or exact alias)."""
    station = await get_station_by_code(db, code)
    if station is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Station '{code}' not found",
        )
    return StationOut.model_validate(station)
