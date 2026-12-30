#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

echo "=== ScopeLens Local Launcher (Team Tiger T37) ==="

if [ ! -d "$BACKEND/.venv" ]; then
  echo "[1/4] Creating Python virtual environment..."
  python3 -m venv "$BACKEND/.venv"
fi
if [ ! -f "$BACKEND/.env" ]; then
  cp "$BACKEND/.env.example" "$BACKEND/.env"
  echo "Created backend/.env — add GEMINI_API_KEY there for live Gemini mode (otherwise Demo Heuristic Mode runs)."
fi
echo "[2/4] Installing backend Python dependencies..."
"$BACKEND/.venv/bin/pip" install -r "$BACKEND/requirements.txt"

if [ ! -f "$FRONTEND/.env.local" ]; then
  cp "$FRONTEND/.env.example" "$FRONTEND/.env.local"
fi
if [ ! -d "$FRONTEND/node_modules" ]; then
  echo "[3/4] Installing frontend npm dependencies..."
  (cd "$FRONTEND" && npm install)
fi

echo "[4/4] Starting Backend (port 8000) and Frontend (port 3000)..."
(cd "$BACKEND" && ./.venv/bin/uvicorn app.main:app --reload --port 8000 --env-file .env) &
BACK_PID=$!
trap "kill $BACK_PID 2>/dev/null || true" EXIT

(cd "$FRONTEND" && npm run dev)
