# TVET Prime Standalone Survey Management Platform

A standalone survey platform built with Next.js, FastAPI, and a dedicated MySQL database.

- [Architecture](docs/ARCHITECTURE.md)
- [Local setup](docs/SETUP.md)
- [MVP roadmap](docs/ROADMAP.md)
- [Production deployment](docs/PRODUCTION_DEPLOYMENT.md)

The repository contains an intentional application skeleton. Follow the setup guide to install
dependencies; do not run project generators over the existing `frontend/` or `backend/migrations/`
directories.

Local Docker quick start:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
docker compose up --build -d
curl http://localhost:8000/health
```

See the setup guide for MySQL credentials, migrations, production Compose, and safe volume
cleanup.


## Local development commands

```bash
# Start the development servers, build the images if necessary
docker compose up --build -d

# View logs
docker compose logs -f

# Stop the development servers
docker compose down
```
