# Rules Knowledge Base (KB) Gaps

All entries in `data/knowledge/*.yaml` start as `status: draft` and must be reviewed and promoted to `status: verified` by a human before serving in `APP_ENV=production`.

## Topics Currently Needing Official Source Verification / Completion
1. `missed_train_rules` — Exact TDR/refund eligibility and time window after train departure varies by ticket type (e-ticket vs PRS counter) and needs direct IRCTC circular text before promotion to `verified`.
2. `platform_ticket_rules` — Validity window and station-specific pricing vary by railway zone/station and need direct Indian Railways circular citation.
3. All other 14 drafted entries (`cancellation_refund`, `tdr_filing`, `cancelled_train_refund`, `waitlist_rac_chart`, `chart_preparation_timing`, `boarding_point_change`, `tatkal_rules`, `luggage_allowance`, `concessions`, `valid_id_requirements`, `lost_and_found`, `rail_madad_complaint`, `alarm_chain_misuse`, `travelling_with_pets`) — drafted from official Indian Railways/IRCTC/Rail Madad web sources on `2026-12-10` and awaiting human sign-off (`status: verified`, `verified_by`).

## Live Unanswered Questions
Unanswered user rules queries are logged in the `kb_gaps` table and can be inspected via `GET /api/v1/admin/kb-gaps` (requires `X-Admin-Key`).
