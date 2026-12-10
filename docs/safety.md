# RailMitra Emergency & Safety Mode

## Disclaimer
**RailMitra is an automated railway information assistant and is NOT an emergency service.**
- RailMitra does **not** dispatch help, police, medical teams, or railway staff.
- In any real emergency, always call official helplines directly:
  - **139** — Indian Railways Integrated Helpline (press **1** for urgent medical or security assistance)
  - **182** — RPF Security Helpline
  - **112** — National Emergency Number (Police / Ambulance / Fire)
  - **Rail Madad Portal:** https://railmadad.indianrailways.gov.in

## How Detection Works
- Runs **deterministically** via `backend/app/chatbot/safety/detector.py` and `lexicon.yaml` **before** PII scrubbing, language detection, NLU classification, LLM fallback, and rate limiting.
- Covers English, Hindi, Hinglish, and Marathi (Devanagari & Roman) across: harassment/molestation/stalking, theft/snatching/robbery, medical emergency, fire/smoke, accident/derailment, missing/lost child, threatening/drunk passenger, feeling unsafe at night, and general panic keywords.
- Informational queries (e.g., *"what is the fine for pulling the alarm chain?"*) are excluded via explicit informational patterns and routed to the Rules Knowledge Base (Feature F).
- Emergency messages are **never** sent to any LLM and are logged with PII masked (`is_emergency=True`, `needs_review=True`) for 90-day retention review via `GET /api/v1/admin/safety-triggers`.

## Contact Freshness
Contacts live in `config/emergency_contacts.yaml` with `source_url` and `last_verified`. In `production` mode, a startup warning is logged if `last_verified` is older than 90 days.
