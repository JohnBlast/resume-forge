#!/bin/bash
# Run backend and frontend together for local development
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

# Start backend in background
echo "Starting backend on http://localhost:8000..."
(cd backend && ./run.sh) &
BACKEND_PID=$!

# Kill backend when script exits (Ctrl+C or frontend stops)
cleanup() {
  echo ""
  echo "Shutting down..."
  kill $BACKEND_PID 2>/dev/null || true
}
trap cleanup EXIT

# Wait for backend to be ready (first run can take 60s+ for spacy download)
echo "Waiting for backend (may take a minute on first run)..."
BACKEND_READY=0
for i in {1..120}; do
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    BACKEND_READY=1
    break
  fi
  sleep 1
done

if [ "$BACKEND_READY" -ne 1 ]; then
  echo "Error: Backend did not start in time. Check the terminal for backend errors."
  kill $BACKEND_PID 2>/dev/null || true
  exit 1
fi

echo "Backend ready."

# Start frontend in foreground (so Ctrl+C stops everything)
echo "Starting frontend on http://localhost:5173..."
cd frontend && npm run dev
