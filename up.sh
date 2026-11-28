#!/bin/bash
# Build TorrServer and the player proxy, then publish the player on BIND_IP.
set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Wrote .env. Set BIND_IP, then run ./up.sh again."
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

: "${BIND_IP:?Set BIND_IP in .env}"
: "${DATA_ROOT:?Set DATA_ROOT in .env}"

mkdir -p "$DATA_ROOT/torrserver"

docker compose \
  -f compose.yaml \
  --env-file .env \
  up -d --build "$@"
