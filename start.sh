#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🚀 Launching CrazyBear Quant & AI Engine on http://127.0.0.1:8765 ..."
(
  cd "$ROOT_DIR/apps/engine"
  uv run uvicorn crazybear_engine.main:app --host 127.0.0.1 --port 8765
) &
ENGINE_PID=$!

echo "⚡ Launching CrazyBear Precision Dark Terminal UI on http://127.0.0.1:3000 ..."
(
  cd "$ROOT_DIR/apps/web"
  pnpm dev
) &
WEB_PID=$!

trap 'echo "Stopping CrazyBear Terminal..."; kill $ENGINE_PID $WEB_PID 2>/dev/null || true' EXIT INT TERM
wait
