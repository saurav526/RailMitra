# Messaging Channels Setup & Compliance Guide

## 1. Telegram Bot Setup
1. Open `@BotFather` in Telegram, run `/newbot`, and copy `TELEGRAM_BOT_TOKEN`.
2. Set a strong random `TELEGRAM_WEBHOOK_SECRET` in `.env`.
3. For local development without a public HTTPS URL, set `TELEGRAM_MODE=polling`.
4. For production webhooks:
   ```bash
   python backend/scripts/set_telegram_webhook.py --url https://your-domain.com/api/v1/webhooks/telegram
   ```

## 2. WhatsApp Business Cloud API (Meta)
Before launching WhatsApp in production, verify all requirements against **Meta's current Business Solution & WhatsApp Cloud API Terms**:
- **Business Verification**: Meta Business Manager account must complete business verification.
- **Phone Number Registration**: Dedicated phone number registered in WhatsApp Cloud API (`WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`).
- **Explicit Opt-In**: Proactive train alerts require documented user opt-in; users can opt out anytime via `STOP` / `/stop`.
- **Template Approval**: Outside the 24-hour customer-service window, only pre-approved templates (`backend/config/whatsapp_templates.yaml`) may be sent. Submit the EN/HI/MR texts in Meta's dashboard for approval before enabling.
- **Pricing & Billing**: Meta bills per 24-hour conversation/template category (Utility/Service); monitor conversation volume and set billing alerts.
- **Automated Messaging Policy**: Ensure responses remain strictly transactional/informational and adhere to Meta's automated messaging and spam policies.
- **Phone Privacy**: RailMitra stores only salted SHA-256 hashes and rotatable encrypted phone tokens (`PHONE_HASH_SALT`, `PHONE_ENCRYPTION_KEY`) and never logs raw phone numbers.
