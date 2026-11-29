#!/usr/bin/env bash
# Run the full stack locally (API + engine in-process + built web app) on :8080.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT/services/engine:$ROOT/services/ai:$ROOT/services/api"
export SECRET_KEY="${SECRET_KEY:-dev-only-secret-change-me}"
[ -f "$ROOT/.env" ] && set -a && . "$ROOT/.env" && set +a
if [ ! -f "$ROOT/apps/web/dist/index.html" ]; then (cd "$ROOT/apps/web" && node build.mjs); fi
exec python3 -m uvicorn caelum_api.app:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8080}" --proxy-headers
