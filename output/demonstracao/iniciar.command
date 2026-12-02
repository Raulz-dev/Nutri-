#!/bin/zsh
set -euo pipefail
DEMO_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$DEMO_DIR/../.." && pwd)"
DEMO_VENV="/tmp/nutri-tcc-venv"
cd "$PROJECT_DIR/backend"
UV_PROJECT_ENVIRONMENT="$DEMO_VENV" uv sync --dev --locked
"$DEMO_VENV/bin/python" "$DEMO_DIR/demo.py"
"$DEMO_VENV/bin/python" "$DEMO_DIR/demo.py" serve &
DEMO_BACK_PID=$!
trap 'kill "$DEMO_BACK_PID" 2>/dev/null || true' EXIT INT TERM
cd "$PROJECT_DIR/frontend"
VITE_API_URL=http://127.0.0.1:8001/api/v1 npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
