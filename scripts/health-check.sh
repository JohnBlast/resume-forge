#!/bin/bash
# Health check script for ResumeForge — verifies backend and optional frontend
set -e

BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"
FRONTEND_URL="${FRONTEND_URL:-http://localhost:5173}"

echo "=== ResumeForge Health Check ==="
echo ""

# Backend health
echo "Checking backend at $BACKEND_URL..."
if curl -sf "$BACKEND_URL/health" > /dev/null; then
  echo "  ✓ Backend healthy"
  curl -s "$BACKEND_URL/health" | python3 -m json.tool 2>/dev/null || curl -s "$BACKEND_URL/health"
else
  echo "  ✗ Backend not reachable (is it running on port 8000?)"
  exit 1
fi

echo ""

# API config (requires backend)
echo "Checking API config..."
if curl -sf "$BACKEND_URL/api/config" > /dev/null; then
  echo "  ✓ API config OK"
else
  echo "  ✗ API config failed"
  exit 1
fi

echo ""

# Optional: frontend (only when using Vite dev server)
echo "Checking frontend at $FRONTEND_URL..."
if curl -sf -o /dev/null -w "%{http_code}" "$FRONTEND_URL" | grep -q "200"; then
  echo "  ✓ Frontend reachable"
else
  echo "  ○ Frontend not running (optional — run 'npm run dev' in frontend/)"
fi

echo ""
echo "=== Health check complete ==="
