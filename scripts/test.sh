#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
export PYTHONPATH="$ROOT/services/engine:$ROOT/services/ai:$ROOT/services/api"
python3 -m pytest -q services/engine/tests services/ai/tests services/api/tests
(cd apps/web && npx tsc -p tsconfig.json && node build.mjs)
echo "Unit/integration OK. For e2e: start scripts/dev.sh, then: node tests/e2e/flow.mjs"
