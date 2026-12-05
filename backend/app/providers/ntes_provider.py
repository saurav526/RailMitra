"""NTES provider stub.

Indian Railways does not provide a documented public API for NTES live running
status, and automated scraping of NTES web pages may violate its terms of
service. This stub intentionally raises NotImplementedError.
"""

from datetime import date

from app.providers.base import LiveDataProvider
from app.schemas.train import RunningStatusDetail

_NTES_NOTICE = (
    "NTESProvider is intentionally not implemented. Indian Railways has no documented "
    "public live-status API, and scraping NTES may violate its terms of service. "
    "Use MockLiveDataProvider for development or a licensed ThirdPartyProvider for production."
)


class NTESProvider(LiveDataProvider):
    """Stub provider for NTES — raises NotImplementedError by design."""

    name = "ntes"

    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        raise NotImplementedError(_NTES_NOTICE)

    async def get_running_trains(self) -> list[tuple[str, date]]:
        raise NotImplementedError(_NTES_NOTICE)

    async def health_check(self) -> bool:
        raise NotImplementedError(_NTES_NOTICE)
