# Setup — commands to actually initiate both projects

Run these on your dev machine (or the VPS). The zip you received already has the folder/file
skeleton with TODO markers — these commands turn `backend/` and `frontend/` into real, runnable
projects on top of that skeleton.

## 0. Prerequisites

```bash
node -v      # 18+ recommended
python3 -v   # 3.11+ recommended
docker -v
docker compose version
```

## 1. Repo

```bash
cd survey-platform
git init
git add .
git commit -m "chore: initial file skeleton"
```

## 2. Backend (FastAPI)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# initialize alembic properly (the migrations/ folder already exists as a stub —
# this will fill in alembic.ini and migrations/env.py for real)
alembic init -t generic migrations
# then wire migrations/env.py to app.db.base.Base.metadata and app.core.config.settings

cp .env.example .env   # fill in real secrets before running

# run locally without docker, once app/main.py has a real FastAPI() instance
uvicorn app.main:app --reload --port 8000
```

## 3. Frontend (Next.js)

The stub tree already has the `app/`, `components/`, `lib/`, `types/` folders laid out. Initialize
the actual Next.js project in place:

```bash
cd frontend
npx create-next-app@latest . --typescript --tailwind --eslint --app --src-dir=false --import-alias "@/*"
# When prompted about overwriting existing files, keep your stub files (say no to overwrite)
# where it conflicts with app/layout.tsx, next.config.js, tsconfig.json — merge manually instead.

npm install lucide-react recharts

cp .env.example .env.local   # fill in NEXT_PUBLIC_API_BASE_URL

npm run dev
```

## 4. MySQL (dedicated container, not shared with the main app)

Handled via `docker-compose.yml` once filled in — service name `mysql`, its own named volume
`mysql_data`, its own DB name/user (e.g. `survey_db` / `survey_user`), never exposed publicly.

## 5. Bring the whole stack up locally

```bash
cd survey-platform
docker compose up --build
```

## 6. Nginx (VPS only, not local dev)

Point the existing Nginx service at the containers per `nginx/survey.conf`:

```
survey.tvetprime.co.ke        → frontend container, internal port 3000
survey.tvetprime.co.ke/api    → api container, internal port 8000
```

## 7. Parallel workstream — main TVET Prime app

Someone with access to the main app repo needs to add, in parallel with Day 1–2:

- `POST /api/integrations/surveys/v1/respondents/verify`
- `GET /api/integrations/surveys/v1/institutions`
- `GET /api/integrations/surveys/v1/institutions/{ref}/departments`
- a client-credentials or signed-request auth mechanism for the survey backend to authenticate

This is not in the `survey-platform/` repo — it's a separate change to the existing TVET Prime
codebase, and the survey backend's verification and institution-sync services are blocked on it.
