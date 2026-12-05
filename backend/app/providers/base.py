"""Abstract base class and error hierarchy for live train data providers."""

from abc import ABC, abstractmethod
from datetime import date

from app.schemas.train import RunningStatusDetail


class ProviderError(Exception):
    """Base exception for all live data provider errors."""


class ProviderUnavailable(ProviderError):
    """Raised when an upstream provider is unreachable or returns 5xx."""


class TrainNotFound(ProviderError):
    """Raised when the requested train number is unknown to the provider."""


class RateLimited(ProviderError):
    """Raised when the upstream provider rejects a request due to rate limits."""


class InvalidResponse(ProviderError):
    """Raised when the upstream provider returns malformed or unparseable data."""


class LiveDataProvider(ABC):
    """Abstract interface for fetching normalized live train running status."""

    name: str = "base"

    @abstractmethod
    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        """Fetch normalized live running status for a train and origin start_date."""

    @abstractmethod
    async def get_running_trains(self) -> list[tuple[str, date]]:
        """Return (train_no, start_date) pairs for currently active trains."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if the provider is currently healthy and reachable."""
