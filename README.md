# RailMitra

A production-style, multilingual (English, Hindi, Hinglish, Marathi) chatbot for Indian Railways travellers. Ask about a train in natural language and get its live running status, delay, next station, expected platform, and recalculated ETA.

## Quick Start (Phase 1)

```bash
cp .env.example .env
docker compose up --build
```

Verify the backend health endpoint:
```bash
curl http://localhost:8000/api/v1/health
```

## Architecture
- **Backend**: Python 3.11, FastAPI, SQLAlchemy + Alembic, Pydantic v2
- **DB / Cache**: PostgreSQL 16, Redis 7
- **Workers**: Celery + Redis broker
- **NLU**: Rule-based + fuzzy matching (`rapidfuzz`) + `scikit-learn` intent classifier, optional LLM fallback behind a feature flag
- **Frontend**: React + Vite + Tailwind CSS (PWA, mobile-first)
- **Infra**: Docker Compose, Nginx, GitHub Actions CI

## Next Steps for Production
- Configure a licensed third-party live train status API (`THIRDPARTY_API_BASE_URL`, `THIRDPARTY_API_KEY`) and set `LIVE_DATA_PROVIDER=thirdparty` (see `docs/data_sources.md`).
- Set WhatsApp Cloud API (`WHATSAPP_TOKEN`, `WHATSAPP_VERIFY_TOKEN`) and Telegram Bot (`TELEGRAM_BOT_TOKEN`) credentials for messaging channels.
- Optionally enable LLM fallback (`ENABLE_LLM_FALLBACK=true`, `LLM_API_KEY`).
- Provision TLS certificates in Nginx / Kubernetes Ingress and managed Postgres/Redis instances.
