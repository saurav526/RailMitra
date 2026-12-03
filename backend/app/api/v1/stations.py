"""Station lookup and fuzzy search API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.station import StationOut, StationSearchMatch
from app.services.station_service import get_station_by_code, search_stations

router = APIRouter(prefix="/stations", tags=["stations"])


@router.get("/search", response_model=list[StationSearchMatch], summary="Fuzzy search stations")
async def search_stations_endpoint(
    q: str = Query(..., min_length=1, description="Station code, name, or alias"),
    limit: int = Query(5, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
) -> list[StationSearchMatch]:
    """Search stations by code, name (EN/HI/MR), or alias."""
    return await search_stations(db, q, limit=limit)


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
