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
- `tvet_prime_client.py` uses the server-only Laravel survey integration bearer token
- `institution_sync_service.py` + `/admin/institutions/sync` — stores institutions by full domain and marks missing records inactive
- departments are fetched and cached on demand for 24 hours, scoped by institution + external department ID
- `verification_service.py` implements the Laravel verification contract but remains internal until campaign-institution link resolution exists
- structured application logs record safe request/outcome metadata; no integration-log database table is required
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
- Computed effective availability from persisted lifecycle state and UTC date windows; no scheduler or GET mutation
- Atomic active-institution selection before first publication, then frozen membership with per-link enable/disable
- 256-bit public link generation with SHA-256 public lookup plus an authenticated encrypted admin-retrieval copy
- Publish validation (section 9.8 checklist) enforced server-side
- Campaign + institutions + link manager pages in admin frontend

**Exit check:** admin can publish a real campaign against 1–2 pilot institutions and copy distinct secure public links. Public link resolution and the respondent experience begin on Day 5.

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

**Implemented:** case-preserving email/admission verification, trusted-domain link resolution, role
selection and HttpOnly sessions, locked role-filtered definitions, the section runner, revisioned
full-snapshot autosave, resume, conditional/dependent visibility, authoritative validation, atomic
anonymous submission, participant-side idempotency, pilot rate limits, and token-safe access logging.
Migration head: `20260812_0007`.

## Day 6 — Analytics, reports, exports
- `analytics_service.py`: overview, per-institution, per-role, per-question, technical, support, training, comments
- Aggregate/dashboard analytics threshold of 1; respondent-row CSV export preflight remains at 5
- Admin analytics pages + charts
- Privacy-preflighted respondent CSV export; free text is explicit opt-in and spreadsheet cells are formula-safe
- Synchronous read-only streaming for pilot scale; no export-job table, Redis, Celery, or public temporary files

**Exit check:** admin can view live-updating analytics for the pilot campaign and download a CSV of anonymous responses.

**Implemented:** anonymous-only overview, dimension and question analytics; stable-code technical,
support and training views; protected comments; Africa/Nairobi reporting dates; server-side primary and
complementary suppression; exact campaign submission totals; and campaign-wide CSV export guarded by
institution + role + department cohort privacy checks. No Day 6 migration or persistent export job was
introduced.

## Day 7 — Hardening + ship
- Administrator session versioning, password policy, account management, and final-admin lockout protection
- Durable, safe administrative audit history and a consolidated local-data dashboard
- Bounded login rate limiting, explicit Origin validation for cookie-authenticated mutations, and pinned JWT algorithm
- Privacy tests: submitted responses, exports, and audit data contain no identifiers, answer values, tokens, or passwords
- Production deployment checks: migrations, frontend lint/type/build, Nginx/TLS, backup/restore, and a real-institution smoke test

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
