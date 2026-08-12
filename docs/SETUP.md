# Local project setup

The repository already contains the intentional backend and frontend application trees. It is
also already initialized for Alembic and Next.js, so **do not run** `alembic init` or
`create-next-app` in these directories. Those generators only create new projects and refuse to
merge into a non-empty skeleton.

## 0. Prerequisites

```bash
node -v      # 22.22.2+ (22.23.1 is known to work)
npm -v       # 11.x or 12.x (12.0.2 is pinned by frontend/package.json)
python3 -v   # 3.11+ recommended
docker -v
docker compose version
```

If you use `fnm`, select the already installed compatible runtime:

```bash
fnm use 22.23.1
fnm default 22.23.1
```

## 2. Backend (FastAPI)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# The backend file is the sole source for FastAPI settings and secrets.
cp .env.example .env
# Docker uses mysql:3306. Override DATABASE_URL only when running on the host.

# Alembic is already initialized and wired to Base.metadata.
# After the SQLAlchemy models are implemented and MySQL is running:
dotenv -f .env run -- alembic revision --autogenerate -m "initial schema"
dotenv -f .env run -- alembic upgrade head

# run locally without docker, once app/main.py has a real FastAPI() instance
uvicorn app.main:app --env-file .env --reload --port 8000
```

Use `pip install -r requirements-dev.txt` when you also need pytest. SQLAlchemy is the backend
ORM, `app/db/session.py` owns the engine and request-scoped sessions, and Alembic owns all schema
changes. Import each completed model in `app/models/__init__.py` before autogenerating a revision.

Generate three independent 256-bit secrets and paste them into the matching `backend/.env` values:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"  # APP_SECRET_KEY
python3 -c "import secrets; print(secrets.token_hex(32))"  # JWT_SECRET_KEY
python3 -c "import secrets; print(secrets.token_hex(32))"  # IDENTIFIER_HASH_SECRET
chmod 600 .env
```

Do not reuse a value between settings, commit `.env`, or copy development secrets into
production.

When running outside Docker, prefix Alembic commands with `dotenv -f .env run --` so they receive
the backend environment. `alembic check`, `revision --autogenerate`, `current`, and `upgrade`
connect to the configured database. A connection error before MySQL is running is expected and is
not an Alembic initialization error.

## 3. Frontend (Next.js)

The Next.js metadata is already merged around the existing `app/`, `components/`, `lib/`, and
`types/` trees:

```bash
cd frontend
npm install --allow-remote=all
# npm 12 needs the command-scoped allowance for Tailwind's registry-hosted WASM fallback.

cp .env.example .env.local
# Fill in NEXT_PUBLIC_API_BASE_URL.

npm run lint
npm run typecheck
npm run dev
```

Use `npm ci --allow-remote=all` for clean/reproducible installs once `package-lock.json` exists.
The reviewed install scripts for `sharp` and `unrs-resolver` are explicitly allowed in
`package.json`; npm 12 keeps all unlisted lifecycle scripts blocked by default.

The route files that are still on the roadmap export minimal placeholders so a production build
can succeed without deleting the planned routes:

```bash
npm run build
```

## 4. Bring up MySQL and the full development stack

The official MySQL 8.4 LTS image initializes `survey_db` and `survey_user` on the first start and
stores its data in the named `mysql_data` volume. The root `.env` contains only Compose/MySQL and
frontend values; `backend/.env` contains all FastAPI settings and secrets. Create both, then start
the stack:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
docker compose up --build -d
```

Inside Compose, `backend/.env` must use the service hostname and internal MySQL port:

```dotenv
DATABASE_URL=mysql+pymysql://survey_user:survey_pass@mysql:3306/survey_db
```

When running FastAPI directly on the host, override `DATABASE_URL` for that process with
`mysql+pymysql://survey_user:survey_pass@localhost:3307/survey_db`. Keep the root MySQL values
synchronized with the credentials embedded in the backend URL. If a password contains URL-special
characters, URL-encode it in `DATABASE_URL`.

Compose waits for MySQL, applies `alembic upgrade head`, starts FastAPI, waits for its combined
health check, and finally starts Next.js. Verify the stack with:

```bash
docker compose ps
curl http://localhost:8000/health
```

The frontend is at `http://localhost:3000`, the API docs are at
`http://localhost:8000/docs`, and local MySQL is bound only to `127.0.0.1:3307` (container port
3306). Port 3307 avoids collisions with a MySQL server already installed on the host.

On first API startup, the development stack creates one administrator from the `SEED_ADMIN_*`
values in `backend/.env`. The example credentials are `admin@tvetprime.co.ke` /
`Admin123!ChangeMe`. Change that password before using the stack with other people. Seeding is idempotent:
once the email exists, later startup runs never overwrite its password or account details.
Seed and administrator-management passwords must be 12–128 characters and include uppercase,
lowercase, number, and symbol characters.

Aggregate dashboard analytics use `ANALYTICS_MIN_GROUP_SIZE=1`; respondent-row CSV exports have
their separate `EXPORT_MIN_COHORT_SIZE=5` privacy preflight. Keep both values in `backend/.env`.

Useful lifecycle commands:

```bash
docker compose logs -f api
docker compose down
```

`docker compose down` keeps the database. Use `docker compose down --volumes` only when you
intentionally want to delete all local MySQL data and initialize it again.

## 5. Production Compose

Production uses immutable images: Gunicorn/Uvicorn for FastAPI and Next.js standalone output.
MySQL has no host port in production. Set infrastructure/frontend values in root `.env`, set all
FastAPI values and strong secrets in `backend/.env`, set `APP_ENV=production` and
`APP_DEBUG=false`, then run the production file directly:

```bash
docker compose -f docker-compose.prod.yml up --build -d
docker compose -f docker-compose.prod.yml ps
```

Use `/api/v1` for `NEXT_PUBLIC_API_BASE_URL` when Nginx exposes the frontend and API on one domain.
Because this public value is embedded during `next build`, rebuild the frontend after changing it.

## 6. Nginx (VPS only, not local dev)

Point the existing Nginx service at the containers per `nginx/survey.conf`:

```
survey.tvetprime.co.ke        → frontend container, internal port 3000
survey.tvetprime.co.ke/api    → api container, internal port 8000
```

Keep `access_log off` for `/s/` and `/api/v1/public/surveys/`: both paths contain public capability
tokens. Development Uvicorn and production Gunicorn access logging are disabled in the supplied
Compose commands. Safe structured application logs use route templates and never request bodies,
cookies, identifiers, tokens, HMACs, answers, or comments.

## 7. TVET Prime integration

The Laravel Phase 2 endpoints are complete. Configure their base URL and bearer token only in the
FastAPI environment:

```dotenv
TVET_PRIME_API_BASE_URL=https://app.tvetprime.co.ke/api/integrations/surveys/v1
TVET_PRIME_SURVEY_INTEGRATION_TOKEN=replace_with_the_server_only_token
TVET_PRIME_DEPARTMENT_CACHE_HOURS=24
TRUSTED_PROXY_NETWORKS=
```

Never place the bearer token in a `NEXT_PUBLIC_*` variable. When FastAPI runs in Docker, the base
URL must resolve from inside the API container; container-local `localhost` does not refer to the
Laravel application.

`TRUSTED_PROXY_NETWORKS` is a comma-separated list of immediate reverse-proxy IP addresses or CIDR
networks allowed to supply `X-Forwarded-For`. Leave it empty locally. In production, configure only
the actual Nginx-to-API network; forwarded addresses from every other peer are ignored.

Public participation identifiers are case-sensitive. The survey sends the outer-trimmed email or
admission number to Laravel exactly as entered and uses that same case-preserving value for its HMAC.
Respondents must enter the identifier exactly as stored in the main TVET Prime system.

## 8. Load the pilot questionnaire

The authoritative May–August 2026 questionnaire has a reviewed JSON fixture in the backend image.
It is a deployment input for the builder, not a second runtime questionnaire format. The importer
creates normal sections, questions, options, matrices, role visibility, dependent options, and
conditional rules, then runs the same validation used before version locking.

Apply migrations and perform a rollback-only validation first:

```bash
docker compose exec -T api alembic upgrade head
docker compose exec -T api python -m app.commands.seed_questionnaire tvet_prime_customer_experience_2026 --dry-run
```

Create the editable draft only after validation succeeds:

```bash
docker compose exec -T api python -m app.commands.seed_questionnaire tvet_prime_customer_experience_2026
```

This operation is safe to repeat with the unchanged fixture. It uses `SEED_ADMIN_EMAIL` by default
and prints direct preview, builder, and review URLs. For production, run the same commands against
the production Compose project:

```bash
docker compose -f docker-compose.prod.yml exec -T api alembic upgrade head
docker compose -f docker-compose.prod.yml exec -T api python -m app.commands.seed_questionnaire tvet_prime_customer_experience_2026 --dry-run
docker compose -f docker-compose.prod.yml exec -T api python -m app.commands.seed_questionnaire tvet_prime_customer_experience_2026
```

If the committed fixture is later revised, the importer stops instead of silently replacing the
existing draft. Review the diff and use `--replace-editable` only when overwriting that editable
copy is intentional. Previously locked and superseded versions remain immutable.

## 9. Configure and test campaign links

FastAPI constructs campaign links from this backend-only setting:

```dotenv
SURVEY_PUBLIC_BASE_URL=http://localhost:3000
```

Set it to the externally reachable survey origin in production, for example
`https://survey.tvetprime.co.ke`. Do not include `/api` and do not place this setting or any raw
campaign token in frontend environment files. Apply the Day 4 migration with the normal startup or
explicitly with `docker compose exec -T api alembic upgrade head`, then use the Campaigns admin page
to create a draft, assign active institutions, validate, and publish it. The link manager can always
reconstruct the current URL from its SHA-256 lookup hash and authenticated encrypted token copy.
Changing `APP_SECRET_KEY` without a controlled key-rotation migration makes existing encrypted link
copies unreadable; keep that production secret stable and backed up.
