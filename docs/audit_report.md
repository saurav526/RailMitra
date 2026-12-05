# RailMitra — Honest Audit Report (Phases 1–7)

> **Audit Date**: 2026-12-05
> **Environment**: Windows host (Python 3.14, Node 24.13) with Docker Compose validated via `docker compose config -q`. Note: Docker Desktop daemon was not running on the audit host (`//./pipe/dockerDesktopLinuxEngine` unavailable), so live multi-container `docker compose up` runtime checks are marked **PARTIAL (config valid, daemon not started)** and verified via in-process FastAPI + SQLite + in-memory Redis instead.

## Summary Counts (Before vs. After Audit Fixes)

| Status | Before Audit | After Audit | Notes |
|---|---|---|---|
| **WORKING** | 18 | **20** | Added `/api/v1/health/ready`, `.gitattributes`, 14 Windows `.bat`/`.ps1` scripts, and `scripts/smoke_test.py` |
| **PARTIAL** | 4 | **2** | Live Docker Compose runtime (daemon stopped on host) & `--cov` percentage (host lacks `pytest-cov`, runs inside Docker) |
| **STUBBED** | 6 | **6** | Intentional stubs: `ThirdPartyProvider`, `NTESProvider`, `PNRStatusHandler`, `SeatAvailabilityHandler`, `SMSChannel`, `refresh_schedules_task` |
| **MISSING** | 2 | **0** | Fixed: `/api/v1/health/ready` and Windows `scripts/*.bat` + `scripts/*.ps1` |

---

## Phase-by-Phase Audit Matrix

| Phase | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Project tree, config, `.env.example`, `pyproject.toml` | **WORKING** | Verified files on disk + `test_health_ok`, `test_health_degraded` |
| 1 | `/api/v1/health` & `/api/v1/health/ready` | **WORKING** | `smoke_test.py --in-process`: `[PASS] GET /api/v1/health`, `[PASS] GET /api/v1/health/ready` |
| 1 | Docker Compose multi-container boot | **PARTIAL** | `docker compose config -q` exited `0`; `docker compose up` failed on host because Docker Desktop daemon is stopped |
| 2 | SQLAlchemy 2.0 models + 3 Alembic migrations | **WORKING** | `alembic upgrade head --sql` & `downgrade 0001_initial_schema:base --sql` exited `0` |
| 2 | Sample dataset (66 stations, 26 trains, 183 stops) & 5-stage pipeline | **WORKING** | `run_pipeline.py` steps 1–4 passed (`valid=True errors=0`); `test_pipeline_load_is_idempotent` passed |
| 2 | Static station/train search & route endpoints | **WORKING** | `test_static_endpoints.py` (3/3 passed) + `smoke_test.py` |
| 3 | `MockLiveDataProvider`, `ProviderChain` circuit breaker, `CacheService`, `ETAService`, `LocationService` | **WORKING** | `test_mock_provider.py`, `test_provider_factory.py`, `test_cache_service.py`, `test_eta_service.py`, `test_providers.py` |
| 3 | Live status, location, station board, admin endpoints | **WORKING** | `test_live_status_api.py` + `smoke_test.py` (overnight, 2-day, cancelled, `X-Cache: STALE`) |
| 3 | Celery worker (`run_poll_batch`) | **WORKING** | `smoke_test.py`: 26/26 trains polled in 115 ms |
| 3 | Gemini LLM client scaffold | **WORKING** | `test_llm_client.py` (4/4 passed with mocked SDK) |
| 4 | PII scrubber, entity extractor, 15-intent classifier, dialogue & `POST /api/v1/chat` | **WORKING** | `test_entity_extractor.py`, `test_intent_classifier.py` (85-query fixture >=90% intent, >=95% train), `test_chat_api.py` |
| 5 | Multilingual detector (`en`, `hi`, `hi-Latn`, `mr`, `mr-Latn`), Devanagari digits, templates | **WORKING** | `evaluate.py` (macro-F1 `0.9553` EN, `1.0000` HI/HI-Latn/MR/MR-Latn), `test_multilingual_nlu.py` (160 queries), `test_templates_multilingual.py`, `test_multilingual_chat_api.py` |
| 6 | React + Vite + Tailwind PWA (`dist/sw.js`, <150 KB gzip budget) | **WORKING** | `npm run build` (`28.91 kB` gzipped initial JS), `npm test` (4/4 Vitest passed) |
| 7 | Telegram, WhatsApp, SMS channel adapters & webhooks | **WORKING** | `test_channels.py` (2/2) + `test_webhooks_and_alerts.py` (2/2) + `smoke_test.py` |
| 7 | Proactive alerts with deduplication & `STOP` opt-out | **WORKING** | `smoke_test.py`: `Alert fired once and deduplicated`, `STOP honoured` |
| 7 | Windows `.bat`/`.ps1` scripts & `.gitattributes` | **WORKING** | Created 14 scripts in `scripts/` + `.gitattributes` |

---

## Known-Risk Checks

| Check | Result | Evidence |
|---|---|---|
| **Secret scan** | **PASS** | Python regex scan across all source/config files returned `Secret scan hits: []` |
| **PII never in logs / LLM** | **PASS** | `test_pii_scrubber_preserves_5_digit_train_numbers` + `test_ten_scripted_multi_turn_dialogues` (`1234567890` not in reply/logs) |
| **Hallucinated LLM output rejected** | **PASS** | `test_llm_nlu_fallback_valid_invalid_hallucination_and_injection` & `test_gemini_multilingual_fallback_rejects_hallucination_and_maps_clarification` |
| **Prompt-injection ignored** | **PASS** | `<USER_MESSAGE>` delimiters + `test_llm_nlu_fallback_valid_invalid_hallucination_and_injection` |
| **Unknown platform never guessed** | **PASS** | `test_handlers_and_response_builder` (`platform_unknown` template) |
| **Midnight-crossing & 2-day dates** | **PASS** | `test_time_utils.py` (4/4 passed) |
| **Devanagari UTF-8 round-trip** | **PASS** | `test_hindi_hinglish_marathi_multi_turn_and_utf8_roundtrip` (`१२९५१` & `गाड़ी` preserved in API, DB `ChatLog`, Redis) |

---

## Hardcoded / Placeholder Data, TODOs & Mocked Tests
1. **Sample Timetable (`data/raw/*.csv`)**: Realistic development-only data (66 stations, 26 trains). Marked in `data/raw/README.md`.
2. **Intentional Stubs**:
   - `backend/app/providers/thirdparty_provider.py` (`TODO`: map chosen licensed vendor's JSON fields in `_map_response_to_status` and `get_running_trains`).
   - `backend/app/providers/ntes_provider.py` (raises `NotImplementedError` intentionally).
   - `backend/app/chatbot/handlers/pnr_status.py` & `seat_availability.py` (redirect to IRCTC).
   - `backend/app/channels/sms.py` (in-memory mock only).
   - `backend/workers/refresh_schedules.py` (daily stub).
3. **Mocked/In-Memory Tests**:
   - Integration tests (`test_static_endpoints.py`, `test_live_status_api.py`, `test_chat_api.py`, `test_multilingual_chat_api.py`, `test_webhooks_and_alerts.py`) use a real SQLite DB seeded by `05_load_to_db.py` + an in-memory Redis stand-in (`_MemRedis`) and `MockLiveDataProvider` so the full suite runs offline without Docker/network.
   - `test_llm_client.py` mocks the `google-genai` SDK (no real Gemini API calls in CI).
   - `frontend/src/components/ChatWindow.test.jsx` and `LanguageSwitcher.test.jsx` mock `globalThis.fetch`.
