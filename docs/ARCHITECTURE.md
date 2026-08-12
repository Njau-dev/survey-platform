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
├── docker-compose.prod.yml  immutable production API/frontend + MySQL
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

- **Survey definition**: `survey_template` owns one editable `survey_content_set`; every `survey_version` owns an independently copied content set containing sections, questions, options, matrix rows, role visibility, and conditional rules. Campaigns reference an immutable locked version, never live template content.
- **Distribution**: `survey_campaign → campaign_institution` (one institution snapshot per campaign distribution). A distribution keeps a unique SHA-256 token hash for public lookup plus a Fernet-authenticated encrypted copy derived from the backend `APP_SECRET_KEY` so authenticated administrators can retrieve the current public URL. Raw tokens, URLs, hashes, and ciphertext are excluded from logs and general campaign responses.
- **Local cache of main system data**: `institution`, `department` (synced via API, never authoritative).
- **Identity-aware, pre-submission**: `participant_record`, `draft_response`, `draft_answer`.
- **Anonymous, post-submission**: `submitted_response`, `submitted_answer` — no FK back to `participant_record`.
- **Operational**: future `follow_up_request`, `export_job`, and `audit_log` records. Integrations use structured safe application logs; there is intentionally no integration-log database table.

The identity/anonymity split (section 17 of the product doc) is the single most important architectural rule in this system — it shows up in the DB schema (no shared key between `participant_record` and `submitted_response`), in `submission_service.py` (runs the anonymization as one DB transaction), and in every analytics/export query (must never join back to participation).

## 5. API surface (backend/app/api/v1)

- `/admin/auth/*` — login, logout, refresh, password reset
- `/admin/users/*` — admin account management
- `/admin/survey-templates/*`, `/admin/sections/*`, `/admin/questions/*`, `/admin/options/*`, `/admin/rules/*` — builder, validation, and role preview
- `/admin/survey-versions/*` — draft snapshot review, approve-and-lock, history, and current-version selection
- `/admin/campaigns/*`, `/admin/campaigns/{id}/institutions/*` — campaign lifecycle, membership, and persistent current-link management
- `/admin/institutions/*` — sync from main app
- `/admin/campaigns/{id}/analytics/*` — overview/institutions/roles/questions/technical/support/training/comments/comparison
- `/admin/campaigns/{id}/exports`, `/admin/exports/{id}` — report generation
- `/public/surveys/{campaign_slug}/{institution_slug}/{public_token}/*` — resolve, verify, role, start, session, locked definition, draft autosave, and submit
- `/health` — combined API readiness response, including database and future integration checks

Full path list is in the product document section 20 — the stub files in `app/api/v1/` mirror it 1:1.

## 6. Integration contract with the main TVET Prime app

The main TVET Prime application exposes the completed Phase 2 HTTPS/JSON contract:

- `GET /api/integrations/surveys/v1/health`
- `GET /api/integrations/surveys/v1/institutions`
- `GET /api/integrations/surveys/v1/institutions/{domain}/departments`
- `POST /api/integrations/surveys/v1/respondents/verify`

FastAPI authenticates every call with the server-only survey integration bearer token. Institution
domains are the external identity. The survey application never accesses landlord or tenant
databases directly. Public respondent verification is exposed only through a valid
campaign-institution capability; that stored distribution supplies the trusted full domain. The
browser never supplies a trusted institution or domain.

## 7. Privacy/security mechanisms and where they live

| Mechanism | File |
|---|---|
| Case-preserving identifier classification + HMAC hashing | `backend/app/services/identifier_service.py` |
| Verification call to main app | `backend/app/services/verification_service.py`, `backend/app/integrations/tvet_prime_client.py` |
| Draft → submission anonymization transaction | `backend/app/services/submission_service.py` |
| Duplicate prevention | unique constraint on `campaign_institution_id + identifier_hash` in `participant_record` |
| Small-group suppression | `backend/app/services/analytics_service.py` |
| Rate limiting (login + verification) | `backend/app/middleware/rate_limit.py` |
| Audit logging with redaction | `backend/app/services/audit_service.py`, `backend/app/core/logging.py` |

Email addresses and admission numbers are trimmed only at their outer edges. Their alphabetic casing
is preserved exactly for both Laravel lookup and participant HMAC generation because casing is
identity-significant in the main platform. The public UI instructs respondents to enter either value
exactly as stored in TVET Prime.

Final submission is one transaction: it locks the participant and draft, validates the complete
locked questionnaire, writes only analytical context and answers to anonymous tables, deletes the
identity-linked draft, minimizes the participant, and commits once. Anonymous tables have no
participant, identifier, session, draft, verification, or idempotency field or foreign key.

## 8. Background jobs (Phase 9, not required for MVP demo)

Redis + Celery worker + Celery Beat scheduler will be added to the production Compose stack in
Phase 9. They run as their own containers and queue and never share the main TVET Prime app's job
queue. Day 4 campaign availability does not depend on a scheduler: the API computes the effective
status from the stored lifecycle state and UTC date window without mutating records on reads.
Potential later tasks include institution sync, export generation, and cleanup of expired exports
and stale verification sessions.

## 9. What's deliberately deferred past day 7

- Drag-and-drop builder UX (move-up/move-down is enough for MVP)
- MFA for admins
- Full incremental institution sync (manual "Sync now" button is enough for MVP)
- PDF executive summary polish (CSV/basic export is enough for MVP)
- Bot protection beyond rate limiting
