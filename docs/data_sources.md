# Live & Static Data Sources

## Critical Data & Licensing Rule
Indian Railways does **not** offer a documented public live-status API.
- **NTES Scraping Prohibited**: Automated scraping of `enquiry.indianrail.gov.in` (NTES) or IRCTC may violate their Terms of Service and intellectual property rights. `NTESProvider` (`backend/app/providers/ntes_provider.py`) intentionally raises `NotImplementedError`.
- **Provider Adapter Pattern**:
  1. `MockLiveDataProvider` (default): Deterministic-per-seed simulator using static schedules and IST time progression. Safe for offline development, demos, and CI.
  2. `ThirdPartyProvider` (`backend/app/providers/thirdparty_provider.py`): Config-driven adapter (`THIRDPARTY_API_BASE_URL`, `THIRDPARTY_API_KEY`) with exponential backoff retries and circuit-breaker fallback.
  3. `ProviderChain` (`PROVIDER_CHAIN=thirdparty,mock`): Falls through on `ProviderUnavailable` or `RateLimited` and serves stale Redis cache if all providers are down.

## Static Schedule Data
Files in `data/raw/` (`stations.csv`, `trains.csv`, `schedules.csv`) are **sample development datasets**. For production, replace them with an officially licensed timetable feed from CRIS / IRCTC or an authorized commercial aggregator.
