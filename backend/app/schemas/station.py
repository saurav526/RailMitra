"""Pydantic schemas for station endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StationBoardItem(BaseModel):
    """Single train entry on a station live board."""

    train_no: str
    train_name: str
    status: str
    scheduled_arrival: datetime | None = None
    expected_arrival: datetime | None = None
    scheduled_departure: datetime | None = None
    expected_departure: datetime | None = None
    delay_minutes: int = 0
    platform: str | None = None
    has_departed: bool = False


class StationBoardOut(BaseModel):
    """Live arrival/departure board for a station."""

    station_code: str
    station_name: str
    window_hours: int
    generated_at: datetime
    trains: list[StationBoardItem] = []


class StationOut(BaseModel):
    """Canonical station response schema."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    name_hi: str | None = None
    name_mr: str | None = None
    state: str
    zone: str
    latitude: float | None
    longitude: float | None
    is_junction: bool


class StationSearchMatch(BaseModel):
    """Fuzzy station search match with confidence score."""

    station: StationOut
    score: float
    matched_on: str
