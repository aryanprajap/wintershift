#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8008}"

echo "Applying migrations & checking demo seed..."
(cd "$ROOT_DIR/backend" && .venv/bin/alembic upgrade head && .venv/bin/python scripts/seed_demo.py)

echo "Starting WinterShift backend on http://127.0.0.1:$BACKEND_PORT ..."
(cd "$ROOT_DIR/backend" && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$BACKEND_PORT" --reload) &
BACK_PID=$!

cleanup() {
  kill "$BACK_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting WinterShift frontend on http://localhost:5173 ..."
cd "$ROOT_DIR/frontend"
VITE_BACKEND_URL="http://127.0.0.1:$BACKEND_PORT" npm run dev
