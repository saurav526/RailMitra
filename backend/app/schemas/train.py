"""Pydantic schemas for train and route endpoints."""

from datetime import time

from pydantic import BaseModel, ConfigDict


class TrainOut(BaseModel):
    """Canonical train response schema."""

    model_config = ConfigDict(from_attributes=True)

    number: str
    name: str
    name_hi: str | None = None
    type: str
    source_code: str
    destination_code: str
    runs_on: str
    classes_available: list[str]
    avg_speed_kmph: float


class RouteStopOut(BaseModel):
    """Single stop along a train's route."""

    model_config = ConfigDict(from_attributes=True)

    stop_sequence: int
    station_code: str
    station_name: str
    arrival_time: time | None = None
    departure_time: time | None = None
    day_offset: int
    distance_km: float
    halt_minutes: int
    default_platform: str | None = None


class TrainRouteOut(BaseModel):
    """Train metadata paired with its ordered route stops."""

    train: TrainOut
    stops: list[RouteStopOut]


class TrainSearchMatch(BaseModel):
    """Fuzzy train search match with confidence score."""

    train: TrainOut
    score: float
    matched_on: str


class TrainBetweenItem(BaseModel):
    """Train running between two specified stations."""

    train: TrainOut
    from_station_code: str
    to_station_code: str
    departure_time: time | None = None
    arrival_time: time | None = None
    departure_day_offset: int
    arrival_day_offset: int
    distance_km: float
