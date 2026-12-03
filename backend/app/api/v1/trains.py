"""Train lookup, route, and trains-between-stations API endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.train import TrainBetweenItem, TrainOut, TrainRouteOut, TrainSearchMatch
from app.services.train_service import (
    get_train_by_number,
    get_train_route,
    get_trains_between,
    search_trains,
)

router = APIRouter(prefix="/trains", tags=["trains"])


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
