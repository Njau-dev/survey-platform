# Survey backend

FastAPI backend with SQLAlchemy and Alembic migrations.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# All FastAPI settings and secrets live here. Compose loads this file for the API service.
cp .env.example .env
```

Alembic is initialized in `migrations/`. Do not run `alembic init` again. Apply the committed
migrations after MySQL starts:

```bash
dotenv -f .env run -- alembic upgrade head
dotenv -f .env run -- alembic check
```

See [`../docs/SETUP.md`](../docs/SETUP.md) for the full setup sequence.

The combined readiness check is available at:

- `GET /health`
- `GET /api/v1/health`

Both paths test the API process and execute `SELECT 1` against MySQL. They return HTTP 503 when
the database is unavailable, so Docker Compose can prevent dependent services from starting.

## Privacy thresholds

`ANALYTICS_MIN_GROUP_SIZE=1` controls aggregate analytics and dashboard disclosure. It must not
be reused for respondent-row exports: `EXPORT_MIN_COHORT_SIZE=5` is the independent CSV privacy
preflight. Configure both values in `backend/.env`.

## Seed the pilot questionnaire

The May–August 2026 TVET Prime questionnaire is stored as a reviewed, version-controlled fixture
and imported through the normal builder models. Seeding is explicit; it does not run during API
startup.

From the repository root, validate the full questionnaire without writing anything:

```bash
docker compose exec -T api python -m app.commands.seed_questionnaire tvet_prime_customer_experience_2026 --dry-run
```

Then create the editable draft:

```bash
docker compose exec -T api python -m app.commands.seed_questionnaire tvet_prime_customer_experience_2026
```

The command uses `SEED_ADMIN_EMAIL` as the owner unless `--admin-email` is supplied. Re-running the
same fixture is a no-op. If reviewed fixture content changes, the command refuses to overwrite the
existing editable graph unless `--replace-editable` is explicitly supplied; locked historical
versions are never changed.
