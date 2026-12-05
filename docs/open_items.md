# Open Items Before Public Launch

Items below cannot be completed without external credentials, commercial licenses, or human review:

1. **Licensed Live Train & Timetable Data**:
   - Obtain a commercial/official Indian Railways data feed and implement vendor field mapping in `backend/app/providers/thirdparty_provider.py`.
   - Replace sample CSVs in `data/raw/` with official schedules and set `PROVIDER_CHAIN=thirdparty,mock`.
2. **Native Speaker Translation Review**:
   - Review all `DRAFT` templates in `backend/app/chatbot/responses/templates/` (`hi.yaml`, `mr.yaml`, `hi_latn.yaml`, `mr_latn.yaml`) and update `docs/translation_review.md`.
3. **WhatsApp Business Cloud API & Telegram Bot**:
   - Complete Meta Business verification, register a WhatsApp phone number, submit `backend/config/whatsapp_templates.yaml` for Meta approval, and configure `WHATSAPP_*`, `PHONE_HASH_SALT`, `PHONE_ENCRYPTION_KEY`, `TELEGRAM_BOT_TOKEN`, and `TELEGRAM_WEBHOOK_SECRET` in `.env`.
4. **PNR & Seat Availability**:
   - Integrate an authorized IRCTC/CRIS partner API into `pnr_status.py` and `seat_availability.py`.
5. **Docker Desktop / Live Stack & Coverage Gate**:
   - Start Docker Desktop and run `scripts\up.bat` + `scripts\seed.bat` + `python scripts/smoke_test.py` + `docker compose exec backend pytest tests -v --cov=app --cov=workers --cov-report=term-missing` (host Python lacked `pytest-cov`).
6. **Production Secrets, TLS & Dependency Scan**:
   - Set a strong `ADMIN_API_KEY`, configure TLS certificates in `infra/k8s/ingress.yaml`, and run `pip-audit` / `trivy` against built Docker images in CI.
