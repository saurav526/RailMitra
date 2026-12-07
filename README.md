<div align="center">

# RailMitra

**Production-Grade Multilingual AI Assistant & Real-Time Tracking Platform for Indian Railways**

[![CI](https://github.com/saurav526/RailMitra/actions/workflows/ci.yml/badge.svg)](https://github.com/saurav526/RailMitra/actions/workflows/ci.yml)
[![Data Validation](https://github.com/saurav526/RailMitra/actions/workflows/validate-data.yml/badge.svg)](https://github.com/saurav526/RailMitra/actions/workflows/validate-data.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React PWA](https://img.shields.io/badge/React-Vite%20PWA-61DAFB?logo=react&logoColor=black)](https://vitejs.dev/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis 7](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

RailMitra is an end-to-end engineering platform that delivers real-time train status, delay analytics, station boards, and proactive disruption alerts across **Web (PWA)**, **Telegram**, and **WhatsApp**. Built for Indian Railways commuters, it combines a deterministic, low-latency multilingual NLU engine (**English, Hindi, Hinglish, Marathi, and Marathi-Latin**) with a guarded Gemini LLM fallback, a circuit-broken live data provider chain, and stale-safe Redis caching.

## Table of Contents

1. [Core Capabilities](#core-capabilities)
2. [System Architecture](#system-architecture)
3. [Repository Structure](#repository-structure)
4. [Quick Start](#quick-start)
5. [API Reference](#api-reference)
6. [Data Pipeline & ML](#data-pipeline--ml)
7. [Testing & Quality Assurance](#testing--quality-assurance)
8. [Security, Privacy & Deployment](#security-privacy--deployment)
9. [Documentation, Roadmap & License](#documentation-roadmap--license)

---

## Core Capabilities

| Domain | Engineering Highlights |
| :--- | :--- |
| **Multilingual Conversational NLU** | Detects and responds across 5 language modes (`en`, `hi`, `hi-Latn`, `mr`, `mr-Latn`), normalizes Devanagari digits (`१२९५१` -> `12951`), classifies 15 railway intents, performs fuzzy station/train resolution (`bombay` -> `CSMT`, `पुणे` -> `PUNE`), and maintains multi-turn slot state in Redis. |
| **Guarded LLM Fallback** | Integrates `google-genai` (Gemini) strictly for low-confidence NLU fallback and clarification, wrapped in `<USER_MESSAGE>` prompt-injection delimiters with schema validation that rejects hallucinated train/station entities. |
| **Resilient Live Tracking** | `ProviderChain` orchestrates `ThirdPartyProvider`, `NTESProvider`, and a deterministic `MockLiveDataProvider` (supporting overnight, multi-day, and cancelled journeys) behind a circuit breaker and Redis stale-while-revalidate cache (`X-Cache: STALE`). |
| **Omnichannel & Proactive Alerts** | Native webhooks for **Telegram** and **WhatsApp Business Cloud API** (plus an extensible `SMSChannel` interface). `NotificationService` evaluates active subscriptions via Celery workers with deduplication and instant `STOP` / `/stop` opt-out compliance. |
| **Lightweight Progressive Web App** | React + Vite + Tailwind CSS PWA with offline service worker (`dist/sw.js`), `<150 KB` gzipped JS budget (`28.91 kB` initial bundle), i18n (`en`, `hi`, `mr`), live chat, station-by-station train tracker with live map, station board, and directory. |
| **Truthful Failure Semantics** | Never fabricates platform numbers (`platform_unknown` template fallback), strips 10-digit PII/PNR values before logging or LLM calls, and handles IST midnight-crossing and 2-day schedules accurately. |

---

## System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Channels"]
        PWA["React + Vite PWA\n(EN / HI / MR)"]
        TG["Telegram Bot\n(Webhook)"]
        WA["WhatsApp Cloud API\n(Signed Webhook)"]
    end

    NGINX["Nginx Reverse Proxy\n(TLS / Static / API Routing)"]

    subgraph Backend["FastAPI Application (backend/app)"]
        API["REST & Webhook Routers\n(/api/v1/*)"]
        CHAT["ChatEngine\nPII Scrubber -> NLU -> Dialogue State -> Handlers"]
        LLM["Gemini Fallback Client\n(google-genai, Anti-Hallucination)"]
        SERVICES["Domain Services\nTrain / Station / ETA / Location / Notification"]
        PROVIDERS["ProviderChain + Circuit Breaker\nThirdParty -> NTES -> MockLiveDataProvider"]
    end

    subgraph Async["Background Workers (Celery)"]
        POLL["poll_live_status\n(Periodic Cache Warmup)"]
        ALERTS["send_alerts\n(Deduped Disruption Push)"]
        REFRESH["refresh_schedules\n(Daily Timetable Sync)"]
    end

    subgraph Data["Data & Observability"]
        PG[("PostgreSQL 16\nTrains, Stations, Routes,\nSubscriptions, ChatLogs")]
        REDIS[("Redis 7\nLive Cache, Stale Fallback,\nDialogue State, Rate Limits")]
        MON["Prometheus + Grafana\nMetrics & Dashboards"]
    end

    PWA --> NGINX
    TG --> NGINX
    WA --> NGINX
    NGINX --> API
    API --> CHAT
    API --> SERVICES
    CHAT -. low-confidence .-> LLM
    CHAT --> SERVICES
    CHAT --> REDIS
    SERVICES --> PROVIDERS
    SERVICES --> REDIS
    SERVICES --> PG
    POLL --> PROVIDERS
    POLL --> REDIS
    ALERTS --> PG
    ALERTS --> REDIS
    API --> MON
```

### Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3.11+, FastAPI, SQLAlchemy 2.0 (async), Alembic, Pydantic v2, Uvicorn |
| **Data & Caching** | PostgreSQL 16, Redis 7 (caching, stale fallback, dialogue state, rate limiting, alert dedup) |
| **Async Workers** | Celery + Celery Beat (`poll_live_status`, `send_alerts`, `refresh_schedules`) |
| **NLU & ML** | Custom 15-intent multilingual classifier, fuzzy entity matcher, `google-genai` fallback, delay prediction & NLU training pipelines (`ml/`) |
| **Frontend** | React, Vite, Tailwind CSS, Service Worker PWA (`dist/sw.js`), Vitest, ESLint, Prettier |
| **Infrastructure** | Docker Compose, Nginx, Kubernetes manifests (`infra/k8s/`), Prometheus, Grafana, GitHub Actions CI/CD |

---

## Repository Structure

```text
RailMitra/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # REST & webhook routers (health, stations, trains, chat, pnr, providers, webhooks)
│   │   ├── channels/        # Channel adapters (telegram.py, whatsapp.py, sms.py)
│   │   ├── chatbot/         # ChatEngine, dialogue state manager, 15 intent handlers, NLU, LLM client, i18n templates
│   │   ├── db/              # Async SQLAlchemy session & Redis client wiring
│   │   ├── models/          # ORM models (train, station, route, user, subscription, chat_log)
│   │   ├── providers/       # ProviderChain circuit breaker + Mock, ThirdParty, NTES providers
│   │   ├── schemas/         # Pydantic v2 request/response contracts
│   │   ├── services/        # CacheService, ETAService, LocationService, NotificationService, Train/Station services
│   │   └── utils/           # IST time utils, PII scrubber, rate limiter
│   ├── workers/             # Celery app & tasks (poll_live_status, send_alerts, refresh_schedules)
│   ├── alembic/             # Database schema migrations
│   └── tests/               # Unit, integration, and multilingual NLU fixture suites
├── frontend/
│   ├── src/
│   │   ├── pages/           # Home, TrackTrain, StationBoard, Directory
│   │   ├── components/      # ChatWindow, LanguageSwitcher, LiveMap, timeline & UI primitives
│   │   ├── i18n/            # Localized UI bundles (en.json, hi.json, mr.json)
│   │   ├── api/             # Typed API clients
│   │   └── store/           # Client state management
│   └── nginx.conf           # SPA + reverse proxy configuration
├── data/
│   ├── raw/                 # Curated Indian Railways CSVs (stations, trains, schedules)
│   ├── processed/           # Generated route_graph.json
│   └── pipeline/            # 5-stage idempotent ETL (01_ingest -> 05_load_to_db) + runner
├── ml/
│   ├── nlu_training/        # Multilingual dataset generation, intent classifier training & F1 evaluation
│   └── delay_prediction/    # Feature engineering, training, and inference modules
├── infra/
│   ├── k8s/                 # Kubernetes deployments (backend, worker, redis) & ingress
│   ├── monitoring/          # Prometheus scrape config & Grafana dashboard JSON
│   └── nginx/               # Edge reverse proxy configuration
├── scripts/                 # Cross-platform helpers (up/down/seed/test/lint/logs/reset-db) & smoke_test.py
├── docs/                    # Architecture, API spec, channels, LLM setup, audit report & open items
└── .github/workflows/       # CI, dataset validation, and deployment pipelines
```

---

## Quick Start

### Prerequisites

- **Docker Desktop** (or Docker Engine + Compose v2)
- **Python 3.11+** (for local scripts, ML pipelines, and in-process smoke tests)
- **Node.js 20+** (optional, for standalone frontend development)

### macOS / Linux

```bash
git clone https://github.com/saurav526/RailMitra.git
cd RailMitra

cp .env.example .env
docker compose up --build -d
make seed
curl http://localhost:8000/api/v1/health
```

### Windows (Command Prompt / PowerShell)

> **OneDrive Note**: Avoid cloning inside a OneDrive-synced directory, which can trigger `EPERM` file-locking errors during `npm install` or Docker volume mounts. Use a local path such as `C:\dev\RailMitra`.

```bat
copy .env.example .env
scripts\up.bat
scripts\seed.bat
python scripts\smoke_test.py
```

PowerShell equivalents (`scripts\up.ps1`, `scripts\down.ps1`, `scripts\seed.ps1`, `scripts\test.ps1`, `scripts\lint.ps1`, `scripts\logs.ps1`, and `scripts\reset-db.ps1`) are also provided.

### Interactive Demo Walkthrough

1. Open the PWA at `http://localhost` (via Nginx) or `http://localhost:5173` (Vite dev server).
2. Try multilingual queries directly in the chat window:
   - **English**: `"Where is 12951 now?"` or `"When will 12951 reach Surat?"`
   - **Hinglish**: `"Mumbai Rajdhani kitni late hai?"`
   - **Hindi**: `"१२९५१ कहाँ है?"`
   - **Marathi**: `"12951 आता कुठे आहे?"`
3. Open **Track Train** to inspect the station-by-station timeline and click **Show Live Map**.
4. Open **Station Board** and search `PUNE` to view upcoming departures and arrivals.
5. Tear down the local stack anytime with `make down` (macOS/Linux) or `scripts\down.bat` (Windows).

---

## API Reference

Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/redoc` when the backend is running. See [`docs/api_spec.md`](docs/api_spec.md) for full schemas.

| Method | Endpoint | Auth / Headers | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Liveness check for API, PostgreSQL, Redis, and optional LLM status |
| `GET` | `/api/v1/health/ready` | Public | Kubernetes / load-balancer readiness probe |
| `GET` | `/api/v1/stations/search?q={query}` | Public | Fuzzy multilingual station search (`pune`, `bombay`, `पुणे`) |
| `GET` | `/api/v1/trains/{train_no}` | Public | Static metadata for a 5-digit train number |
| `GET` | `/api/v1/trains/{train_no}/route` | Public | Ordered station-by-station route and timetable |
| `GET` | `/api/v1/trains/{train_no}/status` | Public | Live running status, delay, ETA, and `X-Cache` (`HIT`/`MISS`/`STALE`) |
| `POST` | `/api/v1/chat` | Rate-limited | Conversational NLU endpoint with multi-turn `session_id` context |
| `POST` | `/api/v1/webhooks/telegram` | `X-Telegram-Bot-Api-Secret-Token` | Telegram Bot webhook (`/track`, `/stop`, natural queries) |
| `POST` | `/api/v1/webhooks/whatsapp` | `X-Hub-Signature-256` | Signed WhatsApp Business Cloud API webhook |
| `POST` | `/api/v1/admin/mock/force-cancel` | `X-Admin-Key` | Deterministic simulation control for testing disruption flows |

### Example Chat Request

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "message": "12951 surat kab pahunchegi"
  }'
```

When upstream providers experience an outage, `GET /api/v1/trains/{train_no}/status` automatically serves the last known snapshot from Redis with `X-Cache: STALE` and `"is_stale": true` in the JSON payload.

---

## Data Pipeline & ML

### 5-Stage Idempotent Timetable ETL

The data pipeline in `data/pipeline/` transforms curated Indian Railways CSV datasets (`data/raw/stations.csv`, `trains.csv`, `schedules.csv`) into a validated route graph (`data/processed/route_graph.json`) and idempotently upserts records into PostgreSQL:

```text
01_ingest.py -> 02_clean.py -> 03_validate.py -> 04_build_route_graph.py -> 05_load_to_db.py
```

- **Dataset Validation**: Automated on every PR via `.github/workflows/validate-data.yml`, enforcing schema integrity, referential consistency across station codes and train numbers, and monotonic stop ordering.
- **Run Pipeline Locally**:
  ```bash
  python data/pipeline/run_pipeline.py
  ```

### NLU Training & Delay Prediction (`ml/`)

- **Multilingual Intent NLU (`ml/nlu_training/`)**: Synthetic + curated dataset generators (`generate_dataset_en.py`, `generate_multilingual_data.py`), classifier training (`train_intent.py`), and evaluation (`evaluate.py`). Verified evaluation benchmarks achieve **0.9553 macro-F1** on English and **1.0000 macro-F1** across Hindi, Hinglish, Marathi, and Marathi-Latin fixtures.
- **Delay Prediction (`ml/delay_prediction/`)**: Modular feature engineering (`features.py`), model training (`train.py`), and inference (`predict.py`) for route-aware ETA estimation.

---

## Testing & Quality Assurance

RailMitra ships with automated unit, integration, multilingual NLU, frontend, and end-to-end smoke suites designed to run both inside Docker and fully offline via SQLite + in-memory Redis.

```bash
# Backend unit & integration tests with coverage
python -m pytest backend/tests -v --cov=app --cov=workers --cov-report=term-missing

# End-to-end smoke suite (offline in-process mode — no Docker required)
python scripts/smoke_test.py --in-process

# End-to-end smoke suite against a live Docker Compose / Nginx stack
python scripts/smoke_test.py --base-url http://localhost:8000 --frontend-url http://localhost

# Static analysis & linting (Python Ruff + Frontend Vitest / ESLint)
python -m ruff check backend data ml
cd frontend && npm test && npm run build
```

### Continuous Integration (`.github/workflows/`)

- **`ci.yml`**: Runs Ruff correctness checks across `backend/`, `data/`, and `ml/`, executes the backend `pytest` suite, and verifies the React/Vite frontend tests and production bundle.
- **`validate-data.yml`**: Validates raw CSV schemas, station/train cross-references, and route graph generation on dataset updates.
- **`deploy.yml`**: Production container build and deployment workflow.

---

## Security, Privacy & Deployment

### Security & Privacy Controls

- **PII Scrubbing**: Automatically redacts 10-digit phone and PNR numbers before persistence (`ChatLog`) or LLM fallback while preserving 5-digit train numbers.
- **LLM Guardrails**: User messages are isolated inside `<USER_MESSAGE>` delimiters to mitigate prompt injection, and model responses are validated against known train/station schemas to reject hallucinations.
- **Webhook & Admin Auth**: Enforces HMAC-SHA256 verification (`X-Hub-Signature-256`) for WhatsApp, secret token headers (`X-Telegram-Bot-Api-Secret-Token`) for Telegram, and `X-Admin-Key` for operational admin endpoints.
- **Rate Limiting**: Redis-backed sliding-window rate limits protect public chat and status APIs.

### Deployment & Observability

- **Containerized Stack**: Multi-service `docker-compose.yml` with Nginx edge routing (`infra/nginx/`), FastAPI backend, Celery worker/beat, PostgreSQL 16, and Redis 7.
- **Kubernetes Manifests**: Production-ready manifests in `infra/k8s/` (`backend-deployment.yaml`, `worker-deployment.yaml`, `redis.yaml`, `ingress.yaml`) wired to `/api/v1/health/ready`.
- **Monitoring**: Prometheus scrape config (`infra/monitoring/prometheus.yml`) and pre-built Grafana dashboard (`infra/monitoring/grafana_dashboard.json`).

---

## Documentation, Roadmap & License

### Documentation Index

- [`docs/architecture.md`](docs/architecture.md) — Detailed system design and data flows
- [`docs/api_spec.md`](docs/api_spec.md) — Endpoint contracts and payload schemas
- [`docs/intents_and_entities.md`](docs/intents_and_entities.md) — NLU taxonomy and slot definitions
- [`docs/llm_setup.md`](docs/llm_setup.md) — Gemini fallback configuration and guardrails
- [`docs/channels.md`](docs/channels.md) — Telegram, WhatsApp, and SMS webhook setup
- [`docs/data_sources.md`](docs/data_sources.md) — Timetable schema and provider integration notes
- [`docs/deployment.md`](docs/deployment.md) — Production container and Kubernetes deployment guide
- [`docs/audit_report.md`](docs/audit_report.md) — Phase 1–7 engineering verification matrix
- [`docs/open_items.md`](docs/open_items.md) — Pre-launch commercial & operational checklist

### Pre-Launch Production Checklist

- [ ] Integrate a licensed Indian Railways live-status vendor in `backend/app/providers/thirdparty_provider.py` and set `PROVIDER_CHAIN=thirdparty,mock`
- [ ] Complete native speaker sign-off for Hindi/Marathi/Hinglish/Marathi-Latin templates (`docs/translation_review.md`)
- [ ] Configure Meta Business Cloud API credentials and approved WhatsApp message templates (`backend/config/whatsapp_templates.yaml`)
- [ ] Connect an authorized IRCTC/CRIS partner API for live PNR and seat availability handlers
- [ ] Provision TLS certificates in `infra/k8s/ingress.yaml` and enable container image scanning (`trivy` / `pip-audit`)

### License

Released under the [MIT License](LICENSE).
