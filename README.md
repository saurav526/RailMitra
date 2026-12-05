# RailMitra

A production-style, multilingual (English, Hindi, Hinglish, Marathi) chatbot for Indian Railways travellers. Ask about a train in natural language and get its live running status, delay, next station, expected platform, and recalculated ETA.

## Quick Start

```bash
cp .env.example .env
docker compose up --build -d
make seed
curl http://localhost:8000/api/v1/health
```

Open the PWA at `http://localhost:5173` (or `http://localhost` via Nginx).

## Architecture
- **Backend**: Python 3.11, FastAPI, SQLAlchemy 2.0 + Alembic, Pydantic v2
- **DB / Cache**: PostgreSQL 16, Redis 7
- **Workers**: Celery + Beat (live status polling, priority tier, proactive alerts)
- **NLU**: Local language detection (`en`, `hi`, `hi-Latn`, `mr`, `mr-Latn`) → Devanagari/Hinglish normalization → rule + `rapidfuzz` entity extraction → TF-IDF + `LinearSVC` intent classifier → optional Gemini fallback (`LLM_ENABLED=false` by default)
- **Channels**: Web PWA, Telegram Bot (webhook + polling), WhatsApp Business Cloud API, SMS stub
- **Frontend**: React 18 + Vite + Tailwind CSS PWA (<30 KB initial JS gzipped, lazy-loaded Leaflet map)

## Next Steps for Production (Pre-Launch Checklist)
1. **Licensed Live Data & Timetable**: Replace `data/raw/*` sample data with an officially licensed timetable feed, implement vendor mapping in `backend/app/providers/thirdparty_provider.py`, set `THIRDPARTY_API_BASE_URL` / `THIRDPARTY_API_KEY`, and set `PROVIDER_CHAIN=thirdparty,mock`.
2. **Native Speaker Template Review**: Have native Hindi and Marathi speakers review all `DRAFT` templates in `backend/app/chatbot/responses/templates/` and update `docs/translation_review.md`.
3. **WhatsApp & Telegram Credentials**: Complete Meta Business verification, submit `backend/config/whatsapp_templates.yaml` for Meta approval, and set `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `PHONE_HASH_SALT`, `PHONE_ENCRYPTION_KEY`, `TELEGRAM_BOT_TOKEN`, and `TELEGRAM_WEBHOOK_SECRET` (see `docs/channels.md`).
4. **PNR & Seat Availability**: Integrate an authorized IRCTC/CRIS partner API into `pnr_status.py` and `seat_availability.py` (currently clean stubs).
5. **TLS, Secrets & Scaling**: Configure TLS certificates in `infra/k8s/ingress.yaml`, set a strong `ADMIN_API_KEY`, use managed PostgreSQL & Redis, and enable Prometheus/Grafana (`infra/monitoring/`).
