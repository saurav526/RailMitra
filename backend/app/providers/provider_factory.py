"""Provider factory with fallback chain and per-provider circuit breakers."""

import time
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.config import get_settings
from app.providers.base import (
    InvalidResponse,
    LiveDataProvider,
    ProviderUnavailable,
    RateLimited,
    TrainNotFound,
)
from app.providers.mock_provider import MockLiveDataProvider
from app.providers.ntes_provider import NTESProvider
from app.providers.thirdparty_provider import ThirdPartyProvider
from app.schemas.train import RunningStatusDetail
from app.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class CircuitBreaker:
    """Simple threshold + cooldown circuit breaker for a single provider."""

    failure_threshold: int = 3
    cooldown_seconds: int = 60
    consecutive_failures: int = 0
    state: str = "closed"  # closed | open | half_open
    opened_at: float | None = None

    def allow_request(self) -> bool:
        """Return True if requests may be sent to the provider."""
        if self.state == "closed":
            return True
        if self.state == "open":
            if self.opened_at is not None and (time.monotonic() - self.opened_at) >= self.cooldown_seconds:
                self.state = "half_open"
                return True
            return False
        return True  # half_open

    def record_success(self) -> None:
        """Reset breaker to closed state after a successful call."""
        self.consecutive_failures = 0
        self.state = "closed"
        self.opened_at = None

    def record_failure(self) -> None:
        """Increment failure count and open breaker if threshold is reached."""
        self.consecutive_failures += 1
        if self.state == "half_open" or self.consecutive_failures >= self.failure_threshold:
            self.state = "open"
            self.opened_at = time.monotonic()


class ProviderChain:
    """Executes live data requests across an ordered chain of providers with circuit breakers."""

    def __init__(
        self,
        providers: list[LiveDataProvider],
        failure_threshold: int | None = None,
        cooldown_seconds: int | None = None,
    ) -> None:
        settings = get_settings()
        threshold = failure_threshold or settings.CIRCUIT_BREAKER_THRESHOLD
        cooldown = cooldown_seconds or settings.CIRCUIT_BREAKER_COOLDOWN_SECONDS
        self.providers = providers
        self.breakers: dict[str, CircuitBreaker] = {
            p.name: CircuitBreaker(failure_threshold=threshold, cooldown_seconds=cooldown)
            for p in providers
        }

    def get_mock_provider(self) -> MockLiveDataProvider | None:
        """Return the MockLiveDataProvider instance in the chain, if present."""
        for p in self.providers:
            if isinstance(p, MockLiveDataProvider):
                return p
        return None

    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        """Try providers in order, falling back on ProviderUnavailable/RateLimited."""
        last_error: Exception | None = None

        for idx, provider in enumerate(self.providers):
            breaker = self.breakers[provider.name]
            if not breaker.allow_request():
                logger.warning(
                    "Skipping provider '%s' (circuit breaker OPEN) for train %s",
                    provider.name,
                    train_no,
                )
                continue

            try:
                result = await provider.get_live_status(train_no, start_date)
                breaker.record_success()
                return result
            except TrainNotFound:
                # Authoritative miss: do not treat as provider outage
                breaker.record_success()
                raise
            except (ProviderUnavailable, RateLimited, InvalidResponse) as exc:
                breaker.record_failure()
                last_error = exc
                next_name = (
                    self.providers[idx + 1].name if idx + 1 < len(self.providers) else "none"
                )
                logger.warning(
                    "Provider '%s' failed for train %s (%s); falling back to '%s' (breaker=%s)",
                    provider.name,
                    train_no,
                    exc,
                    next_name,
                    breaker.state,
                )
                continue

        raise ProviderUnavailable(f"All providers in chain failed: {last_error}")

    async def get_running_trains(self) -> list[tuple[str, date]]:
        """Get active trains from the first healthy provider in the chain."""
        last_error: Exception | None = None
        for provider in self.providers:
            breaker = self.breakers[provider.name]
            if not breaker.allow_request():
                continue
            try:
                result = await provider.get_running_trains()
                breaker.record_success()
                return result
            except (ProviderUnavailable, RateLimited, InvalidResponse) as exc:
                breaker.record_failure()
                last_error = exc
                logger.warning("Provider '%s' failed get_running_trains: %s", provider.name, exc)
                continue
        raise ProviderUnavailable(f"All providers failed get_running_trains: {last_error}")

    async def get_health(self) -> list[dict[str, Any]]:
        """Check health and circuit breaker state for every provider in the chain."""
        items: list[dict[str, Any]] = []
        for provider in self.providers:
            breaker = self.breakers[provider.name]
            try:
                healthy = await provider.health_check()
            except Exception:
                healthy = False
            items.append(
                {
                    "name": provider.name,
                    "healthy": healthy,
                    "circuit_state": breaker.state,
                    "consecutive_failures": breaker.consecutive_failures,
                }
            )
        return items


def build_provider_by_name(name: str) -> LiveDataProvider:
    """Instantiate a single provider by name."""
    key = name.strip().lower()
    if key == "mock":
        return MockLiveDataProvider()
    if key == "thirdparty":
        return ThirdPartyProvider()
    if key == "ntes":
        return NTESProvider()
    raise ValueError(f"Unknown provider name: '{name}'")


_default_chain: ProviderChain | None = None


def get_provider_chain() -> ProviderChain:
    """Return the singleton ProviderChain configured from PROVIDER_CHAIN."""
    global _default_chain
    if _default_chain is None:
        settings = get_settings()
        names = [n.strip() for n in settings.PROVIDER_CHAIN.split(",") if n.strip()]
        if not names:
            names = [settings.LIVE_DATA_PROVIDER]
        providers = [build_provider_by_name(n) for n in names]
        _default_chain = ProviderChain(providers)
    return _default_chain
