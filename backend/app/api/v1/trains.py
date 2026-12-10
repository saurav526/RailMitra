"""Train lookup, route, trains-between-stations, live status, and location endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.providers.provider_factory import ProviderChain, get_provider_chain
from app.schemas.train import (
    LiveStatus,
    RunningStatusDetail,
    TrainBetweenItem,
    TrainLocationOut,
    TrainOut,
    TrainRouteOut,
    TrainSearchMatch,
)
from app.services.cache_service import CacheService
from app.services.train_service import (
    LiveDataUnavailableError,
    TrainNotFoundError,
    get_live_status_service,
    get_train_by_number,
    get_train_location_service,
    get_train_route,
    get_trains_between,
    list_trains,
    search_trains,
)
from app.utils.rate_limiter import rate_limit_dependency

router = APIRouter(prefix="/trains", tags=["trains"])


@router.get("", response_model=list[TrainOut], summary="List all trains")
async def list_trains_endpoint(
    limit: int = Query(3000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> list[TrainOut]:
    """Return all trains ordered by train number."""
    return await list_trains(db, limit=limit, offset=offset)


def get_cache_service() -> CacheService:
    """Dependency returning a CacheService instance."""
    return CacheService()


def get_chain() -> ProviderChain:
    """Dependency returning the configured ProviderChain."""
    return get_provider_chain()


@router.get(
    "/between",
    response_model=list[TrainBetweenItem],
    summary="Find trains between two stations",
)
async def trains_between_endpoint(
    from_station: str = Query(..., alias="from", min_length=1, description="Origin code or name"),
    to_station: str = Query(..., alias="to", min_length=1, description="Destination code or name"),
    travel_date: date | None = Query(None, alias="date", description="Travel date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
) -> list[TrainBetweenItem]:
    """Return direct trains between two stations, optionally filtered by travel date."""
    return await get_trains_between(db, from_station, to_station, travel_date=travel_date)


@router.get("/search", response_model=list[TrainSearchMatch], summary="Fuzzy search trains")
async def search_trains_endpoint(
    q: str = Query(..., min_length=1, description="Train number, name, or alias"),
    limit: int = Query(5, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
) -> list[TrainSearchMatch]:
    """Search trains by number, name, or alias."""
    return await search_trains(db, q, limit=limit)


@router.get("/{number}", response_model=TrainOut, summary="Get train by number")
async def get_train_endpoint(
    number: str,
    db: AsyncSession = Depends(get_db),
) -> TrainOut:
    """Return train metadata for a 5-digit train number."""
    train = await get_train_by_number(db, number)
    if train is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Train '{number}' not found",
        )
    return TrainOut.model_validate(train)


@router.get("/{number}/route", response_model=TrainRouteOut, summary="Get full train route")
async def get_train_route_endpoint(
    number: str,
    db: AsyncSession = Depends(get_db),
) -> TrainRouteOut:
    """Return ordered route stops with IST times and day offsets."""
    route = await get_train_route(db, number)
    if route is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Train '{number}' not found",
        )
    return route


@router.get(
    "/{number}/status",
    response_model=RunningStatusDetail | LiveStatus,
    summary="Get live train running status",
    dependencies=[Depends(rate_limit_dependency)],
)
async def get_train_status_endpoint(
    number: str,
    response: Response,
    travel_date: date | None = Query(None, alias="date", description="Origin start date (YYYY-MM-DD)"),
    detail: bool = Query(False, description="Include full station-by-station event list"),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache_service),
    chain: ProviderChain = Depends(get_chain),
) -> RunningStatusDetail | LiveStatus:
    """Return live running status for a train from Redis cache or provider chain."""
    try:
        full_detail, cache_state, age_seconds = await get_live_status_service(
            db, cache, chain, number, target_date=travel_date
        )
    except TrainNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except LiveDataUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    response.headers["X-Data-Source"] = full_detail.data_source
    response.headers["X-Data-Age-Seconds"] = str(age_seconds)
    response.headers["X-Cache"] = cache_state

    if detail:
        return full_detail
    return LiveStatus.model_validate(full_detail.model_dump(exclude={"stations"}))


@router.get(
    "/{number}/location",
    response_model=TrainLocationOut,
    summary="Get estimated train lat/long location",
    dependencies=[Depends(rate_limit_dependency)],
)
async def get_train_location_endpoint(
    number: str,
    travel_date: date | None = Query(None, alias="date", description="Origin start date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
    cache: CacheService = Depends(get_cache_service),
    chain: ProviderChain = Depends(get_chain),
) -> TrainLocationOut:
    """Return interpolated or exact-station coordinates for a train."""
    try:
        return await get_train_location_service(db, cache, chain, number, target_date=travel_date)
    except TrainNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except LiveDataUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
