#!/usr/bin/env bash
set -Eeuo pipefail

# Application-only rollback. Never performs an Alembic downgrade.
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PREVIOUS_RELEASE_FILE="${ROOT_DIR}/previous-release.env"
if [[ ! -f "${PREVIOUS_RELEASE_FILE}" ]]; then
  echo "No previous release metadata is available." >&2
  exit 1
fi
tag="$(sed -n 's/^IMAGE_TAG=//p' "${PREVIOUS_RELEASE_FILE}" | head -n1)"
[[ -n "${tag}" ]] || { echo "Previous release metadata is invalid." >&2; exit 1; }
exec "${ROOT_DIR}/deploy/deploy.sh" "${tag}"
