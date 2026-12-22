#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${CODESPACE_NAME:?Run inside a GitHub Codespace}"
export PUBLIC_ORIGIN="https://${CODESPACE_NAME}-8000.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
export WEB_PORT=8000
umask 077
secret="$HOME/.twiggy-db-password"
if [[ ! -s "$secret" ]]; then openssl rand -hex 24 > "$secret"; fi
POSTGRES_PASSWORD=$(cat "$secret")
export POSTGRES_PASSWORD
docker compose -p twiggy up --build -d
for attempt in {1..90}; do
  if curl -fs http://127.0.0.1:8000/health >/dev/null; then
    echo "Ready. In Ports set only 8000 to Public for the demo."
    echo "$PUBLIC_ORIGIN/mcp"
    exit 0
  fi
  sleep 2
done
echo "Startup failed. Check docker compose -p twiggy logs web" >&2
exit 1
