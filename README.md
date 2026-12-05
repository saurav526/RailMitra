# RailMitra

A production-style, multilingual (English, Hindi, Hinglish, Marathi) chatbot for Indian Railways travellers. Ask about a train in natural language and get its live running status, delay, next station, expected platform, and recalculated ETA.

## Quick Start

### macOS / Linux
```bash
cp .env.example .env
docker compose up --build -d
make seed
curl http://localhost:8000/api/v1/health
```

### Windows Quick Start (cmd / PowerShell)
> **OneDrive Note**: Placing the repository inside a OneDrive-synced folder can cause file-locking (`EPERM`) during `npm install` or Docker volume mounts. Moving the project to a local path such as `C:\dev\RailMitra` is recommended.

```bat
copy .env.example .env
scripts\up.bat
scripts\seed.bat
python scripts\smoke_test.py
```
(PowerShell equivalents `scripts\up.ps1`, `scripts\down.ps1`, `scripts\seed.ps1`, `scripts\test.ps1`, `scripts\lint.ps1`, `scripts\logs.ps1`, and `scripts\reset-db.ps1` are also included.)

Open the PWA at `http://localhost:5173` (or `http://localhost` via Nginx).

## How to Run the Demo (Non-Developer Guide)
1. Install **Docker Desktop** and **Python 3.11+**, then open a terminal in the `RailMitra` folder.
2. Copy `.env.example` to `.env` (`copy .env.example .env` on Windows, `cp .env.example .env` on Mac/Linux).
3. Start everything with `scripts\up.bat` (Windows) or `docker compose up --build -d` (Mac/Linux).
4. Load the sample trains and stations with `scripts\seed.bat` (Windows) or `make seed` (Mac/Linux).
5. Open your browser to `http://localhost` (or `http://localhost:5173`).
6. Ask `"Where is 12951 now?"`, `"Mumbai Rajdhani kitni late hai?"`, or `"१२९५१ कहाँ है?"`.
7. Tap the **Track Train** tab to see the station-by-station timeline and click **Show Live Map**.
8. Tap the **Station Board** tab and search `PUNE` to see upcoming trains.
9. Run `python scripts/smoke_test.py` to verify all endpoints automatically.
10. Stop everything anytime with `scripts\down.bat` (Windows) or `make down` (Mac/Linux).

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
