# Live & Static Data Sources

## Critical Data & Licensing Rule
Indian Railways does **not** offer a documented public live-status API.
- **NTES Scraping Prohibited**: Automated scraping of `enquiry.indianrail.gov.in` (NTES) or IRCTC may violate their Terms of Service and intellectual property rights. `NTESProvider` (`backend/app/providers/ntes_provider.py`) intentionally raises `NotImplementedError`.
- **Provider Adapter Pattern**:
  1. `MockLiveDataProvider` (default): Deterministic-per-seed simulator using static schedules and IST time progression. Safe for offline development, demos, and CI.
  2. `ThirdPartyProvider` (`backend/app/providers/thirdparty_provider.py`): Config-driven adapter (`THIRDPARTY_API_BASE_URL`, `THIRDPARTY_API_KEY`) with exponential backoff retries and circuit-breaker fallback.
  3. `ProviderChain` (`PROVIDER_CHAIN=thirdparty,mock`): Falls through on `ProviderUnavailable` or `RateLimited` and serves stale Redis cache if all providers are down.

## Static Schedule Data
The files in `data/raw/` are development/reference datasets, not an authoritative current timetable. `trains.csv` includes 2,088 train records from [DataMeet's Indian Railways dataset](https://github.com/datameet/railways). Its README describes the data gathering in 2016 and lists a CC0 license. These records are historical; fields not provided by the source, including operating days and Hindi names, use development defaults. The other raw records and schedule details are sample data and may contain approximations.

For production, replace these files with a current, officially licensed timetable feed from CRIS / IRCTC or an authorized commercial aggregator.
