# RailMitra API Specification (`/api/v1`)

## Health & Metrics
- `GET /api/v1/health`: Returns API, PostgreSQL, Redis, and Gemini LLM (`disabled | ok | rate_limited | error`) status.
- `GET /api/v1/metrics`: Returns `total_chat_turns`, `llm_calls_total`, `llm_fallback_rate`, `llm_failures`.
- `GET /api/v1/providers/health`: Provider chain health, circuit-breaker states, and Redis cache hit rate.

## Stations & Trains
- `GET /api/v1/stations/search?q=&limit=5`: Fuzzy + alias station search.
- `GET /api/v1/stations/{code}`: Station metadata.
- `GET /api/v1/stations/{code}/board?hours=2`: Live arrival/departure board from cached statuses.
- `GET /api/v1/trains/between?from=&to=&date=YYYY-MM-DD`: Direct trains between stations.
- `GET /api/v1/trains/{number}`: Train metadata.
- `GET /api/v1/trains/{number}/route`: Ordered route stops (IST wall-clock + `day_offset`).
- `GET /api/v1/trains/{number}/status?date=YYYY-MM-DD&detail=false`: Live status with `X-Data-Source`, `X-Data-Age-Seconds`, `X-Cache` (`HIT|MISS|STALE`) headers.
- `GET /api/v1/trains/{number}/location`: Interpolated or exact-station coordinates.

## Chat & Sessions
- `POST /api/v1/chat`: Body `{session_id, message, channel, language_hint}`. Returns `{text, quick_replies, card, session_id, intent, confidence, language, script, code_mixed, data_age_seconds, used_llm}`.
- `GET /api/v1/chat/suggestions?lang=en|hi|mr|hi-Latn`: Starter quick replies.
- `PUT /api/v1/sessions/{session_id}/language`: Explicitly override reply language.

## Webhooks & Admin
- `POST /api/v1/webhooks/telegram`: Requires `X-Telegram-Bot-Api-Secret-Token`.
- `GET /api/v1/webhooks/whatsapp`: Meta verification handshake (`hub.mode`, `hub.verify_token`, `hub.challenge`).
- `POST /api/v1/webhooks/whatsapp`: Requires valid `X-Hub-Signature-256` HMAC on raw body.
- `GET /api/v1/admin/chat-logs?page=1&page_size=20&low_confidence_only=false` (requires `X-Admin-Key`).
- `POST /api/v1/admin/mock/{force-delay,force-cancel,outage}` (requires `X-Admin-Key`).
