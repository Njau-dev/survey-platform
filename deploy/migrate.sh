#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_ENV_FILE="${1:-${ROOT_DIR}/.env}"
RELEASE_ENV_FILE="${2:-}"
COMPOSE=(docker compose --env-file "${COMPOSE_ENV_FILE}")
if [[ -n "${RELEASE_ENV_FILE}" ]]; then COMPOSE+=(--env-file "${RELEASE_ENV_FILE}"); fi
"${COMPOSE[@]}" -f "${ROOT_DIR}/docker-compose.prod.yml" run --rm --no-deps api alembic upgrade head
