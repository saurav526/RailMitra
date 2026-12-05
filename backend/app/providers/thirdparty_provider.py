"""Config-driven third-party live train status API provider stub."""

import asyncio
from datetime import date, datetime
from typing import Any

import httpx

from app.config import get_settings
from app.providers.base import (
    InvalidResponse,
    LiveDataProvider,
    ProviderUnavailable,
    RateLimited,
    TrainNotFound,
)
from app.schemas.train import RunningStatusDetail, StationEvent, StationRef
from app.utils.logger import get_logger
from app.utils.time_utils import IST, now_ist

logger = get_logger(__name__)


class ThirdPartyProvider(LiveDataProvider):
    """Adapter for a licensed third-party Indian Railways live status API.

    Includes config-driven base URL and API key, request timeouts, exponential
    backoff retries on transient 5xx/network errors, and strict error mapping.
    """

    name = "thirdparty"

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 5.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.2,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url if base_url is not None else settings.THIRDPARTY_API_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.THIRDPARTY_API_KEY
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self._client = client

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def _request_json(self, method: str, path: str, params: dict[str, Any] | None = None) -> Any:
        if not self.base_url:
            raise ProviderUnavailable("THIRDPARTY_API_BASE_URL is not configured")

        url = f"{self.base_url}{path}"
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                if self._client is not None:
                    resp = await self._client.request(
                        method,
                        url,
                        params=params,
                        headers=self._headers(),
                        timeout=self.timeout_seconds,
                    )
                else:
                    async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                        resp = await client.request(
                            method,
                            url,
                            params=params,
                            headers=self._headers(),
                        )

                if resp.status_code == 404:
                    raise TrainNotFound(f"Train not found at {self.name} provider")
                if resp.status_code == 429:
                    raise RateLimited(f"{self.name} rate limit exceeded")
                if resp.status_code >= 500:
                    raise ProviderUnavailable(f"{self.name} returned HTTP {resp.status_code}")
                if resp.status_code >= 400:
                    raise InvalidResponse(f"{self.name} returned HTTP {resp.status_code}")

                try:
                    return resp.json()
                except ValueError as exc:
                    raise InvalidResponse(f"Invalid JSON from {self.name}: {exc}") from exc

            except (TrainNotFound, InvalidResponse):
                raise
            except (RateLimited, ProviderUnavailable, httpx.RequestError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    delay = self.backoff_base_seconds * (2**attempt)
                    logger.warning(
                        "ThirdPartyProvider attempt %d failed (%s); retrying in %.2fs",
                        attempt + 1,
                        exc,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                if isinstance(exc, (RateLimited, ProviderUnavailable)):
                    raise
                raise ProviderUnavailable(f"{self.name} request failed: {exc}") from exc

        raise ProviderUnavailable(f"{self.name} request failed: {last_exc}")

    def _map_response_to_status(
        self, payload: Any, train_no: str, start_date: date
    ) -> RunningStatusDetail:
        """Map vendor JSON payload to normalized RunningStatusDetail.

        TODO: Adapt field names below to the chosen licensed vendor's exact schema.
        """
        if not isinstance(payload, dict) or "train_no" not in payload:
            raise InvalidResponse("Missing required 'train_no' field in third-party response")

        try:
            last_stn = payload.get("last_crossed_station")
            next_stn = payload.get("next_station")
            stations_raw = payload.get("stations", [])
            stations = [
                StationEvent(
                    station_code=str(s["station_code"]),
                    station_name=s.get("station_name"),
                    scheduled_arrival=_parse_dt(s.get("scheduled_arrival")),
                    expected_arrival=_parse_dt(s.get("expected_arrival")),
                    scheduled_departure=_parse_dt(s.get("scheduled_departure")),
                    expected_departure=_parse_dt(s.get("expected_departure")),
                    delay_minutes=int(s.get("delay_minutes", 0)),
                    platform=s.get("platform"),
                    has_departed=bool(s.get("has_departed", False)),
                    halt_minutes=int(s.get("halt_minutes", 0)),
                    distance_km=float(s.get("distance_km", 0.0)),
                )
                for s in stations_raw
            ]

            return RunningStatusDetail(
                train_no=str(payload["train_no"]).zfill(5),
                train_name=str(payload.get("train_name", f"Train {train_no}")),
                start_date=start_date,
                status=payload.get("status", "running"),
                last_crossed_station=(
                    StationRef(code=last_stn["code"], name=last_stn["name"])
                    if isinstance(last_stn, dict)
                    else None
                ),
                last_crossed_at=_parse_dt(payload.get("last_crossed_at")),
                delay_minutes=int(payload.get("delay_minutes", 0)),
                next_station=(
                    StationRef(code=next_stn["code"], name=next_stn["name"])
                    if isinstance(next_stn, dict)
                    else None
                ),
                next_station_eta=_parse_dt(payload.get("next_station_eta")),
                next_station_scheduled=_parse_dt(payload.get("next_station_scheduled")),
                expected_platform=payload.get("expected_platform"),
                distance_covered_km=float(payload.get("distance_covered_km", 0.0)),
                distance_remaining_km=float(payload.get("distance_remaining_km", 0.0)),
                progress_percent=float(payload.get("progress_percent", 0.0)),
                last_updated=_parse_dt(payload.get("last_updated")) or now_ist(),
                data_source=self.name,
                is_stale=False,
                stations=stations,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidResponse(f"Malformed {self.name} payload: {exc}") from exc

    async def get_live_status(self, train_no: str, start_date: date) -> RunningStatusDetail:
        payload = await self._request_json(
            "GET",
            f"/trains/{train_no.zfill(5)}/status",
            params={"start_date": start_date.isoformat()},
        )
        return self._map_response_to_status(payload, train_no, start_date)

    async def get_running_trains(self) -> list[tuple[str, date]]:
        # TODO: Call vendor's active-trains endpoint if supported.
        payload = await self._request_json("GET", "/trains/running")
        if not isinstance(payload, list):
            raise InvalidResponse("Expected list from /trains/running")
        results: list[tuple[str, date]] = []
        for item in payload:
            if isinstance(item, dict) and "train_no" in item and "start_date" in item:
                results.append((str(item["train_no"]).zfill(5), date.fromisoformat(item["start_date"])))
        return results

    async def health_check(self) -> bool:
        if not self.base_url:
            return False
        try:
            await self._request_json("GET", "/health")
            return True
        except Exception:
            return False


def _parse_dt(val: Any) -> datetime | None:
    if not val:
        return None
    dt = datetime.fromisoformat(str(val))
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=IST)
