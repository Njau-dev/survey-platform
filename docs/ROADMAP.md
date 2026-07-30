# 7-Day Roadmap — MVP for pilot with real users

Scope is deliberately compressed from the product doc's 10 phases into 7 shippable days. Anything
not in here is listed at the bottom as explicitly post-pilot. Each day lists the files (already
stubbed) that should have real code in them by end of day — use that as your "did we skip
anything" checklist.

## Day 1 — Foundation
- Docker Compose brings up `frontend`, `api`, `mysql` together
- FastAPI boots, connects to MySQL, `/health` works
- Next.js boots, hits a placeholder API route
- Alembic migrations run and create all tables from `app/models/*`
- Admin auth: login/logout/refresh/me working end to end (`app/api/v1/admin/auth.py`, `app/services/auth_service.py`, `app/core/security.py`)
- One seeded admin user
- Base admin layout + login page in frontend

**Exit check:** you can log into an empty admin dashboard against real MySQL, in Docker.

## Day 2 — Main-system integration
- `tvet_prime_client.py` implemented against whatever auth mechanism the main app team ships (parallel workstream, see SETUP.md §7)
- `institution_sync_service.py` + `/admin/institutions/sync` — pulls and stores institutions locally
- `verification_service.py` + the outcome states (`verified_active`, `verified_inactive`, `not_found`, `duplicate_records`, `institution_mismatch`, `service_unavailable`)
- `integration_log.py` writes for every call, no PII in the log
- Institutions list page in admin frontend, with a manual "Sync now" button

**Exit check:** admin can trigger a sync and see real institutions from the main system in the local table.

## Day 3 — Survey builder
- Templates, sections, questions, options: full CRUD (`app/api/v1/admin/survey_templates.py` through `options.py`)
- Question types: information block, single choice, multiple choice, short text, long text, and all five rating scales, matrix
- Role visibility on sections/questions
- Conditional rules: create + `validate-rules` endpoint (`rule_engine.py`)
- Version creation/approve/lock (`version_service.py`)
- Builder UI: `components/admin/builder/*`, preview pane
- Load the actual May–August 2026 questionnaire content as the first real template

**Exit check:** the real questionnaire exists as an approved, locked version in the system.

## Day 4 — Campaign management
- Campaign CRUD + status machine (draft/scheduled/published/paused/closed/archived) — `campaign_service.py`
- Institution selection on a campaign
- Public link generation with hashed token storage (`utils/tokens.py`, `campaign_institution.py`)
- Publish validation (section 9.8 checklist) enforced server-side
- Campaign + institutions + link manager pages in admin frontend

**Exit check:** admin can publish a real campaign against 1–2 pilot institutions and get working public links.

## Day 5 — Public questionnaire + privacy/anonymity + duplicate prevention
This is the highest-risk day — the identity/anonymity split needs to be right before any real
respondent touches it, so privacy work (originally phase 6) is pulled forward into the same day
as the public flow instead of done later.

- Link resolution page, trainee/staff choice, verify form → calls `verification_service`
- Prefill confirmation screen
- Participation check (`not_started` / `in_progress` / `submitted`) and draft restore
- Questionnaire runner with autosave (`useAutosave.ts`, `draft_service.py`), progress bar
- Final submission: idempotency key, DB transaction, identity unlinking (`submission_service.py`)
- Duplicate prevention via `campaign_institution_id + identifier_hash` unique constraint
- Completion page

**Exit check:** a test respondent can verify, save progress, come back, resume, and submit exactly once — and you can confirm in the DB that `submitted_response` has zero identity fields.

## Day 6 — Analytics, reports, exports
- `analytics_service.py`: overview, per-institution, per-role, per-question, technical, support, training, comments
- Small-group suppression (default minimum group size 5)
- Admin analytics pages + charts
- CSV export end to end (Excel/PDF can be stubbed as "coming soon" if time is tight)
- `export_job.py` background execution — synchronous is fine for pilot scale if Celery isn't ready yet; swap in Day 7 if time allows

**Exit check:** admin can view live-updating analytics for the pilot campaign and download a CSV of anonymous responses.

## Day 7 — Hardening + ship
- Redis + Celery worker + beat, if not already wired in Day 6 (`workers/*`)
- Security pass: rate limiting on login + verification, CSP headers, HTTPS enforced, secrets out of source control
- Privacy tests from section 35.5 run manually at minimum: submitted responses have no identifiers, exports have no identifiers, audit logs have no identifiers
- Backup: one working `mysqldump` + restore test
- Nginx + TLS on the VPS, real domain routing
- Logging/monitoring: confirm `/health`, `/health/database`, `/health/integrations` all green in prod
- Smoke test full flow in production with 1 real institution before wider pilot rollout

**Exit check:** you would be comfortable sending the public link to real respondents.

---

## Explicitly post-pilot (not in the 7 days)
- Drag-and-drop builder reordering (use move-up/move-down instead)
- Multi-factor admin auth
- PDF executive summary formatting polish
- Full incremental (`updated_since`) institution sync — manual sync is enough for one pilot
- Term-over-term comparison analytics (needs a second campaign to compare against anyway)
- Reminder emails
- Bot/abuse protection beyond basic rate limiting
