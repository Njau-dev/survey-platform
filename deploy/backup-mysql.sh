#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_ENV_FILE="${1:-${ROOT_DIR}/.env}"
BACKUP_DIR="${2:-/data/backups/survey-platform}"
RELEASE_ENV_FILE="${3:-}"
COMPOSE=(docker compose --env-file "${COMPOSE_ENV_FILE}")
if [[ -n "${RELEASE_ENV_FILE}" ]]; then COMPOSE+=(--env-file "${RELEASE_ENV_FILE}"); fi
COMPOSE+=(-f "${ROOT_DIR}/docker-compose.prod.yml")

mkdir -p "${BACKUP_DIR}"
if [[ ! -w "${BACKUP_DIR}" ]]; then
  echo "Backup directory is not writable: ${BACKUP_DIR}" >&2
  exit 1
fi
if ! "${COMPOSE[@]}" ps --status running mysql >/dev/null 2>&1; then
  echo "Survey MySQL is not running; no backup was created." >&2
  exit 1
fi

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="${BACKUP_DIR}/survey-platform-${timestamp}.sql.gz"
temporary="${target}.incomplete"
trap 'rm -f "${temporary}"' EXIT
table_count="$("${COMPOSE[@]}" exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql --protocol=TCP --host=127.0.0.1 --user="$MYSQL_USER" --batch --skip-column-names "$MYSQL_DATABASE" --execute="SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE()"' 2>/dev/null)" || {
  echo "Could not inspect Survey MySQL before backup." >&2
  exit 1
}
if [[ "${table_count}" == "0" ]]; then
  echo "Survey database is empty; no backup required for first initialization."
  exit 0
fi
"${COMPOSE[@]}" exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysqldump --protocol=TCP --host=127.0.0.1 --user="$MYSQL_USER" --single-transaction --routines --triggers --events --no-tablespaces --hex-blob "$MYSQL_DATABASE"' | gzip -c >"${temporary}"
mv -f "${temporary}" "${target}"
trap - EXIT
chmod 0600 "${target}"
echo "Created database backup: ${target}"
