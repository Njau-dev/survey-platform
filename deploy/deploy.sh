#!/usr/bin/env bash
set -Eeuo pipefail

# Deploy prebuilt immutable images. No Git operations or image builds occur here.
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_TAG="${1:-}"
BACKUP_DIR="${BACKUP_DIR:-/data/backups/survey-platform}"
LOCK_FILE="${DEPLOY_LOCK_FILE:-${ROOT_DIR}/.deploy.lock}"
RELEASE_FILE="${ROOT_DIR}/release.env"
PREVIOUS_RELEASE_FILE="${ROOT_DIR}/previous-release.env"
if [[ -z "${IMAGE_TAG}" || ! "${IMAGE_TAG}" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "Usage: $0 <immutable-image-tag>" >&2
  exit 2
fi
if [[ ! -f "${ROOT_DIR}/.env" || ! -f "${ROOT_DIR}/backend.env" ]]; then
  echo "Expected .env and backend.env in ${ROOT_DIR}." >&2
  exit 1
fi

exec 9>"${LOCK_FILE}"
flock -n 9 || { echo "Another Survey deployment is already running." >&2; exit 1; }
candidate="$(mktemp "${ROOT_DIR}/release.env.XXXXXX")"
cleanup() { rm -f "${candidate}"; }
trap cleanup EXIT
printf 'IMAGE_TAG=%s\n' "${IMAGE_TAG}" >"${candidate}"
chmod 0600 "${candidate}"

compose() {
  docker compose --env-file "${ROOT_DIR}/.env" --env-file "${candidate}" -f "${ROOT_DIR}/docker-compose.prod.yml" "$@"
}

echo "Pulling immutable Survey images for ${IMAGE_TAG}..."
compose pull api frontend
compose up -d mysql
for _ in $(seq 1 60); do
  status="$(compose ps --format '{{.Service}} {{.Health}}' mysql 2>/dev/null || true)"
  [[ "${status}" == *healthy* ]] && break
  sleep 2
done
status="$(compose ps --format '{{.Service}} {{.Health}}' mysql 2>/dev/null || true)"
[[ "${status}" == *healthy* ]] || { echo "Survey MySQL did not become healthy." >&2; exit 1; }

"${ROOT_DIR}/deploy/backup-mysql.sh" "${ROOT_DIR}/.env" "${BACKUP_DIR}" "${candidate}"
"${ROOT_DIR}/deploy/migrate.sh" "${ROOT_DIR}/.env" "${candidate}"
compose up -d api frontend

api_port="$(sed -n 's/^API_PORT=//p' "${ROOT_DIR}/.env" | head -n1)"
frontend_port="$(sed -n 's/^FRONTEND_PORT=//p' "${ROOT_DIR}/.env" | head -n1)"
api_port="${api_port:-8001}"
frontend_port="${frontend_port:-3002}"
for _ in $(seq 1 60); do
  if curl -fsS --max-time 3 "http://127.0.0.1:${api_port}/health" >/dev/null 2>&1 && curl -fsS --max-time 3 "http://127.0.0.1:${frontend_port}/healthz" >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -fsS --max-time 5 "http://127.0.0.1:${api_port}/health" >/dev/null
curl -fsS --max-time 5 "http://127.0.0.1:${frontend_port}/healthz" >/dev/null

if [[ -f "${RELEASE_FILE}" ]]; then cp -f "${RELEASE_FILE}" "${PREVIOUS_RELEASE_FILE}"; fi
mv -f "${candidate}" "${RELEASE_FILE}"
trap - EXIT
chmod 0600 "${RELEASE_FILE}"
printf 'DEPLOYED_IMAGE_TAG=%s\nDEPLOYED_AT=%s\n' "${IMAGE_TAG}" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >>"${RELEASE_FILE}"
echo "Survey release ${IMAGE_TAG} is healthy."
