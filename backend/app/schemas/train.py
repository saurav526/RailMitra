"""Pydantic schemas for train, route, and live running status endpoints."""

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict


class StationRef(BaseModel):
    """Lightweight station reference (code + name)."""

    code: str
    name: str


class LiveStatus(BaseModel):
    """Normalized live running status for a train journey."""

    train_no: str
    train_name: str
    start_date: date
    status: Literal["running", "not_started", "cancelled", "terminated", "diverted"]
    last_crossed_station: StationRef | None = None
    last_crossed_at: datetime | None = None
    delay_minutes: int = 0
    next_station: StationRef | None = None
    next_station_eta: datetime | None = None
    next_station_scheduled: datetime | None = None
    expected_platform: str | None = None
    distance_covered_km: float = 0.0
    distance_remaining_km: float = 0.0
    progress_percent: float = 0.0
    last_updated: datetime
    data_source: str
    is_stale: bool = False


class StationEvent(BaseModel):
    """Per-station scheduled and expected timing event along a train's route."""

    station_code: str
    station_name: str | None = None
    scheduled_arrival: datetime | None = None
    expected_arrival: datetime | None = None
    scheduled_departure: datetime | None = None
    expected_departure: datetime | None = None
    delay_minutes: int = 0
    platform: str | None = None
    has_departed: bool = False
    halt_minutes: int = 0
    distance_km: float = 0.0


class RunningStatusDetail(LiveStatus):
    """LiveStatus extended with a full station-by-station event list."""

    stations: list[StationEvent] = []


class TrainLocationOut(BaseModel):
    """Train position (interpolated between stations or exact at a station)."""

    train_no: str
    start_date: date
    mode: Literal["interpolated", "exact_station"]
    latitude: float
    longitude: float
    last_crossed_station: StationRef | None = None
    next_station: StationRef | None = None
    progress_percent: float
    last_updated: datetime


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
    is_junction: bool = False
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
