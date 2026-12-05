#!/usr/bin/env bash
set -euo pipefail

echo "============================================================"
echo "  SmokeTrace AI - Synthetic Environmental Intelligence"
echo "  SYNTHETIC DEMO ENVIRONMENT - ALL DATA IS SIMULATED"
echo "============================================================"

command -v python3 >/dev/null 2>&1 || { echo "[ERROR] python3 not found."; exit 1; }
command -v node >/dev/null 2>&1 || { echo "[ERROR] node not found."; exit 1; }

if lsof -i :8000 >/dev/null 2>&1; then
  echo "[ERROR] Port 8000 is already in use. Stop the existing process first."
  exit 1
fi

if [ ! -d "backend/.venv" ]; then
  echo "[1/4] Creating Python virtual environment..."
  python3 -m venv backend/.venv
fi

echo "[2/4] Installing/verifying Python dependencies..."
backend/.venv/bin/python -m pip install -q -r backend/requirements.txt

if [ ! -d "frontend/node_modules" ]; then
  echo "[3/4] Installing frontend dependencies..."
  (cd frontend && npm install)
fi

echo "[4/4] Building frontend production bundle..."
(cd frontend && npm run build)

echo ""
echo "SmokeTrace AI is running -> http://localhost:8000 (API docs: http://localhost:8000/docs)"
echo ""

export PYTHONPATH="$(pwd)/backend"
exec backend/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
