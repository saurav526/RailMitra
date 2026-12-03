"""Pydantic schemas for station endpoints."""

from pydantic import BaseModel, ConfigDict


class StationOut(BaseModel):
    """Canonical station response schema."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    name_hi: str | None = None
    name_mr: str | None = None
    state: str
    zone: str
    latitude: float
    longitude: float
    is_junction: bool


class StationSearchMatch(BaseModel):
    """Fuzzy station search match with confidence score."""

    station: StationOut
    score: float
    matched_on: str
