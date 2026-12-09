# Live & Static Data Sources

## Critical Data & Licensing Rule
Indian Railways does **not** offer a documented public live-status API.
- **NTES Scraping Prohibited**: Automated scraping of `enquiry.indianrail.gov.in` (NTES) or IRCTC may violate their Terms of Service and intellectual property rights. `NTESProvider` (`backend/app/providers/ntes_provider.py`) intentionally raises `NotImplementedError`.
- **Provider Adapter Pattern**:
  1. `MockLiveDataProvider` (default): Deterministic-per-seed simulator using static schedules and IST time progression. Safe for offline development, demos, and CI.
  2. `ThirdPartyProvider` (`backend/app/providers/thirdparty_provider.py`): Config-driven adapter (`THIRDPARTY_API_BASE_URL`, `THIRDPARTY_API_KEY`) with exponential backoff retries and circuit-breaker fallback.
  3. `ProviderChain` (`PROVIDER_CHAIN=thirdparty,mock`): Falls through on `ProviderUnavailable` or `RateLimited` and serves stale Redis cache if all providers are down.

## Static Schedule Data
The files in `data/raw/` are development/reference datasets, not an authoritative current timetable. `trains.csv` contains 2,359 train records, including 2,088 added records, and `schedules.csv` includes 245,020 stops for those added trains from [DataMeet's Indian Railways dataset](https://github.com/datameet/railways). Its README describes the data gathering in 2016 and lists a CC0 license. These records are historical; fields not provided by the source, including operating days, Hindi names, and platforms, use development defaults. Source day numbers are incomplete or inconsistent, so schedule day offsets were normalized where needed to preserve chronological order. Four train endpoints were aligned to their schedule endpoints where the source records disagreed. Schedule distances are unavailable and stored as `0.0`. Some source stations have no coordinates; those fields are left blank and returned as `null` by the API.

For production, replace these files with a current, officially licensed timetable feed from CRIS / IRCTC or an authorized commercial aggregator.
