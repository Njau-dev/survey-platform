# Production deployment

This document describes the repository-side deployment prepared for the pilot VPS. It does not
create DNS, change host Nginx, create secrets, or deploy anything.

## Architecture

```text
GitHub production branch
    -> GitHub Actions quality gates
    -> Docker Hub linux/amd64 images tagged with the commit SHA
    -> SSH to the VPS deployment user
    -> Docker Compose (frontend, api, mysql)
    -> existing host Nginx
    -> https://survey.tvetprime.co.ke
```

The application containers bind only to `127.0.0.1:3002` (frontend) and `127.0.0.1:8001`
(API). MySQL is private to the Survey Docker network and has no host port. Redis, Celery,
workers, and an Nginx container are not required.

## GitHub configuration

| Name | Type | Purpose |
|---|---|---|
| `DOCKERHUB_USERNAME` | Repository variable | Docker Hub namespace |
| `DOCKERHUB_TOKEN` | Repository secret | Push permission for both images |
| `PROD_HOST` | Environment secret | VPS hostname/address |
| `PROD_SSH_PRIVATE_KEY` | Environment secret | Dedicated deployment key |
| `PROD_SSH_PORT` | Environment variable | `3022` |
| `PROD_SSH_USER` | Environment variable | `pkaranja` |
| `PROD_DEPLOY_PATH` | Environment variable | `/home/pkaranja/survey-platform` |

The workflow never receives application secrets. The deployment environment keeps those on the
VPS. The workflow publishes:

```text
<DOCKERHUB_USERNAME>/survey-platform-api:<commit-sha>
<DOCKERHUB_USERNAME>/survey-platform-frontend:<commit-sha>
```

It also publishes a convenience `production` tag; the VPS always deploys the immutable SHA.

## VPS files

| Path | Purpose | Secret | Owner/action |
|---|---|---:|---|
| `/home/pkaranja/survey-platform/.env` | Compose infrastructure and image release inputs | Contains DB passwords | Created manually |
| `/home/pkaranja/survey-platform/backend.env` | FastAPI runtime settings | Yes | Created manually |
| `/home/pkaranja/survey-platform/release.env` | Last successful image SHA | No | Deployment helper |
| `/home/pkaranja/survey-platform/previous-release.env` | Previous successful SHA | No | Deployment helper |
| `/home/pkaranja/survey-platform/docker-compose.prod.yml` | Versioned production topology | No | Workflow copies |
| `/home/pkaranja/survey-platform/deploy/*.sh` | Versioned deployment helpers | No | Workflow copies |
| `/data/backups/survey-platform/` | Compressed logical MySQL backups | Database data | Created manually/backup helper |

The workflow never copies or deletes `.env` or `backend.env`.

## Backend production values

Use [backend/.env.production.example](../backend/.env.production.example) as the template.
Production requires `APP_ENV=production`, `APP_DEBUG=false`, `WEB_CONCURRENCY=1`, the public
same-origin values, and strong secrets. `TRUSTED_PROXY_NETWORKS` must be set only after confirming
the host Nginx-to-container source network.

The root template is [.env.production.example](../.env.production.example). It fixes the locked
host bindings (`3002` and `8001`) and keeps Docker infrastructure settings separate from API
secrets.

Changing `MYSQL_*` values after the MySQL volume has been initialized does not change existing
database users. Rotate a database password by altering the MySQL account and updating
`backend.env` together.

## First deployment (manual, not automated here)

1. Create the deployment path and backup directory with the agreed ownership.
2. Place `.env` and `backend.env` from the production templates; do not commit them.
3. Generate and securely record `APP_SECRET_KEY`, `JWT_SECRET_KEY`, and
   `IDENTIFIER_HASH_SECRET`. Back up `APP_SECRET_KEY` with disaster-recovery material.
4. Configure the Docker Hub namespace and image tag in `.env`.
   If the Docker Hub repositories are private, log the VPS Docker client in once with a
   read-only Docker Hub credential; do not place that credential in application env files.
5. Copy `docker-compose.prod.yml` and `deploy/*.sh` to the deployment path.
6. Start only MySQL:

   ```bash
   docker compose --env-file .env -f docker-compose.prod.yml up -d mysql
   ```

7. Set the first release SHA in a temporary release file and run the explicit migration helper:

   ```bash
   ./deploy/migrate.sh .env release.env
   ```

8. Start the API and frontend and verify local health endpoints.
9. Remove or unset `SEED_ADMIN_PASSWORD` from `backend.env` after the initial administrator is
   created. The API does not reseed normal deployments.
10. Explicitly seed the questionnaire and sync institutions using the documented application
    commands; neither operation is hidden in deployment.
11. Install the Survey-only Nginx site, run `nginx -t`, and reload only after the test passes.
12. Create DNS for `survey.tvetprime.co.ke`, verify HTTP resolution, then run Certbot for TLS.
13. Run the public-link, verification, draft, submission, admin login, and integration smoke
    checks.

The initial database has no meaningful backup. Subsequent deployments stop if the database backup
fails.

## Routine deployment

Pushing or merging to `production` starts `.github/workflows/deploy-production.yml`:

1. Backend tests, frontend lint, fresh TypeScript check, frontend build, and Compose validation.
2. Docker Hub API and frontend builds for `linux/amd64`.
3. SHA and convenience `production` tags are pushed.
4. Only the Compose file and deployment helpers are copied to the VPS.
5. The VPS helper acquires a `flock` lock, pulls the exact SHA, starts/checks MySQL, creates a
   compressed backup, and runs `alembic upgrade head` exactly once.
6. API and frontend are started, local health endpoints are polled, and release metadata is
   recorded only after success.

- Steps below:

```bash
git commit -m "commit message"
git switch production
git cherry-pick master
git push origin production
```

The GitHub Actions production concurrency group also prevents overlapping workflows. A failed
quality gate, image push, SSH connection, backup, migration, or health check exits non-zero.

## Migrations and backup

API startup never runs migrations. The only routine migration command is:

```bash
./deploy/migrate.sh .env release.env
```

Backups are created by:

```bash
./deploy/backup-mysql.sh .env /data/backups/survey-platform release.env
```

The helper uses `mysqldump --single-transaction --routines --triggers --events --hex-blob`,
compresses to `.sql.gz`, writes an `.incomplete` file first, and never prints passwords. It does
not delete old backups. Copy backups off-server and test restoration as an operational follow-up.

## Rollback

Application-only rollback uses the previous immutable image SHA:

```bash
./deploy/rollback.sh
```

This never runs `alembic downgrade`. After a migration, assess schema compatibility before
rolling application images back. If data restoration is required, stop the application, restore
the matching database dump into a disposable or replacement MySQL instance, restore the exact
matching secrets (especially `APP_SECRET_KEY`), deploy a compatible application SHA, and verify
health before reopening traffic.

## Health checks

Container healthchecks are:

```text
mysql: SQL SELECT 1
api:   GET /health
web:   GET /healthz
```

The deployment helper additionally checks:

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:3002/healthz
```

TVET Prime integration health is deliberately separate. A Laravel outage should not make a
healthy local deployment fail.

## Nginx and TLS

Use [nginx/survey.conf](../nginx/survey.conf) as a Survey-only reference. It routes `/api/` to
`127.0.0.1:8001` and all other paths to `127.0.0.1:3002`. Token-bearing survey paths have
`access_log off`. Do not overwrite `/etc/nginx/nginx.conf`, delete unrelated sites, or change
global TLS settings. Install the site, run `nginx -t`, and reload only after a successful test.

DNS and first Certbot issuance remain manual. Existing certificate renewal remains a host concern.

## Security and secrets

- `APP_SECRET_KEY` encrypts recoverable public campaign tokens. Losing it can make existing public
  links unrecoverable by administrators.
- `IDENTIFIER_HASH_SECRET` protects participant HMAC identity and duplicate prevention. Do not
  rotate it without a migration strategy.
- `JWT_SECRET_KEY` rotation invalidates administrator sessions.
- `TVET_PRIME_SURVEY_INTEGRATION_TOKEN` must be rotated with the Laravel application.
- `MYSQL_PASSWORD` and `MYSQL_ROOT_PASSWORD` require coordinated account/secret changes.

Production disables `/docs`, `/redoc`, and `/openapi.json`; development and tests retain them.
The pilot uses one API worker because rate limits are process-local. Redis/distributed limiting and
multi-worker scaling are intentionally deferred.

## Release troubleshooting

The active release is recorded without secrets in `release.env`:

```bash
grep -E '^(IMAGE_TAG|DEPLOYED_)' release.env
```

Inspect containers and logs without printing environment files:

```bash
docker compose --env-file .env -f docker-compose.prod.yml ps
docker compose --env-file .env -f docker-compose.prod.yml logs --tail=200 api frontend mysql
```

Do not use `docker compose down -v` on a stack containing valuable data.
