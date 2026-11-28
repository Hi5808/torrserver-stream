#!/bin/bash
# Build TorrServer, the player proxy, Homepage, and the per-card installer.
# Optional apps stay down until a card's Install button starts that one app.
set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Wrote .env. Set BIND_IP and HOMEPAGE_ALLOWED_HOSTS, then run ./up.sh again."
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

: "${BIND_IP:?Set BIND_IP in .env}"
: "${CONFIG_ROOT:?Set CONFIG_ROOT in .env}"
: "${DATA_ROOT:?Set DATA_ROOT in .env}"

mkdir -p "$CONFIG_ROOT/homepage" "$DATA_ROOT/torrserver" state
if [[ ! -f "$CONFIG_ROOT/homepage/settings.yaml" ]]; then
  cp -a homepage/. "$CONFIG_ROOT/homepage/"
  echo "Seeded $CONFIG_ROOT/homepage from homepage/."
fi

docker compose \
  -f compose.yaml \
  --env-file .env \
  up -d --build "$@"
