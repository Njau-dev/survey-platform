# System Architecture — TVET Prime Standalone Survey Platform

## 1. Stack (locked)

| Layer | Choice |
|---|---|
| Frontend | Next.js (App Router, TypeScript, Tailwind) |
| Backend | FastAPI (Python) |
| Database | MySQL 8, dedicated container, own volume/credentials |
| Queue/Cache | Redis + Celery (worker + beat scheduler) — added in Phase 9 |
| Deployment | Docker Compose, single stack, on existing VPS |
| Reverse proxy | Existing VPS Nginx |
| Integration | HTTPS/JSON to main TVET Prime app only — no direct DB access |

## 2. Repos / top-level layout

```
survey-platform/
├── backend/          FastAPI app
├── frontend/          Next.js app
├── nginx/              reverse proxy config
├── docs/               this reference set
├── docker-compose.yml       (frontend, api, mysql)
├── docker-compose.prod.yml  (adds worker, scheduler, redis)
└── .env.example
```

Two options going forward: keep `backend/` and `frontend/` in one monorepo (what we scaffolded) or split into two repos later. Monorepo is simplest for a 7-day build.

## 3. Request flow

```
Respondent / Admin browser
        │  HTTPS
        ▼
   Nginx (VPS)
   ├── survey.tvetprime.co.ke        → frontend:3000 (Next.js)
   └── survey.tvetprime.co.ke/api    → api:8000 (FastAPI)
        │
        ▼
   FastAPI (app/)
   ├── survey MySQL (own container/volume) — templates, campaigns, drafts, submissions
   └── TVET Prime main API (external) — institutions, respondent verification only
              │
              ▼
        Main TVET Prime landlord + tenant DBs (survey app never touches these directly)
```

## 4. Domain model (backend/app/models)

Grouped by responsibility:

- **Survey definition**: `survey_template → survey_version → survey_section → survey_question → question_option`, plus `question_role_visibility`, `section_role_visibility`, `question_rule` (conditional logic).
- **Distribution**: `survey_campaign → campaign_institution` (one row per institution per campaign, holds the hashed public token).
- **Local cache of main system data**: `institution`, `department` (synced via API, never authoritative).
- **Identity-aware, pre-submission**: `participant_record`, `draft_response`, `draft_answer`.
- **Anonymous, post-submission**: `submitted_response`, `submitted_answer` — no FK back to `participant_record`.
- **Operational**: `follow_up_request`, `export_job`, `audit_log`, `integration_log`.

The identity/anonymity split (section 17 of the product doc) is the single most important architectural rule in this system — it shows up in the DB schema (no shared key between `participant_record` and `submitted_response`), in `submission_service.py` (runs the anonymization as one DB transaction), and in every analytics/export query (must never join back to participation).

## 5. API surface (backend/app/api/v1)

- `/admin/auth/*` — login, logout, refresh, password reset
- `/admin/users/*` — admin account management
- `/admin/survey-templates/*`, `/admin/sections/*`, `/admin/questions/*`, `/admin/question-options/*`, `/admin/questions/{id}/rules` — builder
- `/admin/survey-versions/*` — approve/lock/duplicate
- `/admin/campaigns/*`, `/admin/campaigns/{id}/institutions/*`, `/admin/campaign-distributions/*` — campaign + link management
- `/admin/institutions/*` — sync from main app
- `/admin/campaigns/{id}/analytics/*` — overview/institutions/roles/questions/technical/support/training/comments/comparison
- `/admin/campaigns/{id}/exports`, `/admin/exports/{id}` — report generation
- `/public/surveys/{public_token}/*` — resolve, verify, start, session, draft, submit, completion
- `/health`, `/health/database`, `/health/integrations`

Full path list is in the product document section 20 — the stub files in `app/api/v1/` mirror it 1:1.

## 6. Integration contract with the main TVET Prime app

This is work that must happen **on the main TVET Prime application**, not in this repo:

- `POST /api/integrations/surveys/v1/respondents/verify`
- `GET /api/integrations/surveys/v1/institutions`
- `GET /api/integrations/surveys/v1/institutions/{ref}/departments`
- `GET /api/integrations/surveys/v1/academic-periods` (optional)
- `GET /api/integrations/surveys/v1/health`
- A client-credentials or signed-request auth mechanism for the survey app to call these securely.

Treat this as its own workstream running in parallel with Day 1–2 of the roadmap — the survey backend's `verification_service.py` and `institution_sync_service.py` are blocked on these existing and being reachable.

## 7. Privacy/security mechanisms and where they live

| Mechanism | File |
|---|---|
| Identifier normalization + HMAC hashing | `backend/app/services/identifier_service.py` |
| Verification call to main app | `backend/app/services/verification_service.py`, `backend/app/integrations/tvet_prime_client.py` |
| Draft → submission anonymization transaction | `backend/app/services/submission_service.py` |
| Duplicate prevention | unique constraint on `campaign_institution_id + identifier_hash` in `participant_record` |
| Small-group suppression | `backend/app/services/analytics_service.py` |
| Rate limiting (login + verification) | `backend/app/middleware/rate_limit.py` |
| Audit logging with redaction | `backend/app/services/audit_service.py`, `backend/app/core/logging.py` |

## 8. Background jobs (Phase 9, not required for MVP demo)

Redis + Celery worker + Celery Beat scheduler, run as their own containers, their own queue — never shares the main TVET Prime app's job queue. Tasks: institution sync, export generation, campaign auto open/close, cleanup of expired exports and stale verification sessions.

## 9. What's deliberately deferred past day 7

- Drag-and-drop builder UX (move-up/move-down is enough for MVP)
- MFA for admins
- Full incremental institution sync (manual "Sync now" button is enough for MVP)
- PDF executive summary polish (CSV/basic export is enough for MVP)
- Bot protection beyond rate limiting
