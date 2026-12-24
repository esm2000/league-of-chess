#!/usr/bin/env bash
# Redeploy production from your own machine: update the server to the latest main,
# run the tests there, and restart only if they pass.
#
#   ./scripts/redeploy-prod.sh
#
# Needs PROD_SSH (for example "user@203.0.113.10") in the environment or in .env, and
# an SSH key that can log in to the server. If the tests fail on the server, the
# version that is running stays up.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ -z "${PROD_SSH:-}" ] && [ -f .env ]; then
    PROD_SSH="$(grep -E '^PROD_SSH=' .env | tail -n 1 | cut -d= -f2- || true)"
fi
if [ -z "${PROD_SSH:-}" ]; then
    echo "Set PROD_SSH (for example user@server-ip) in the environment or in .env" >&2
    exit 2
fi

PROD_PATH="${PROD_PATH:-league-of-chess}"

echo "Redeploying main on $PROD_SSH ..."
ssh -o BatchMode=yes "$PROD_SSH" "cd '$PROD_PATH' && git checkout main && git pull --ff-only && ./scripts/deploy.sh"
