#!/bin/bash
# Mandatory regression gate for AI/code changes.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASELINE_PATH="${BASELINE_PATH:-$ROOT/data/regression-baseline.json}"
DB_PATH="${DB_PATH:-$ROOT/data/resumeforge.db}"
MODE="${1:-}"

if [ -z "$MODE" ]; then
  echo "Usage: ./scripts/regression-gate.sh <baseline|verify> [--allow-data-changes]"
  exit 2
fi

ALLOW_DATA_CHANGES="false"
if [ "${2:-}" = "--allow-data-changes" ]; then
  ALLOW_DATA_CHANGES="true"
fi

run_backend_e2e() {
  echo ""
  echo "[1/6] Backend e2e tests"
  (cd "$ROOT/backend" && .venv/bin/python -m pytest ../scripts/e2e_test.py -q)
}

run_backend_unit_tests() {
  echo ""
  echo "[2/6] Backend unit tests"
  (cd "$ROOT/backend" && .venv/bin/python -m pytest tests/ -q)
}

run_frontend_tests() {
  echo ""
  echo "[3/6] Frontend unit tests"
  (cd "$ROOT/frontend" && npm run test -- --run)
}

run_frontend_build() {
  echo ""
  echo "[4/6] Frontend build"
  (cd "$ROOT/frontend" && npm run build)
}

run_api_smoke_if_up() {
  echo ""
  echo "[5/6] API smoke (when backend is running)"
  if curl -sf --max-time 3 http://localhost:8000/health >/dev/null 2>&1; then
    "$ROOT/scripts/test-api.sh"
  else
    echo "Backend not running on localhost:8000, skipping API smoke."
  fi
}

write_or_verify_fingerprint() {
  echo ""
  echo "[6/6] Data regression fingerprint"
  PYTHON="${ROOT}/backend/.venv/bin/python"
  if [ ! -x "$PYTHON" ]; then
    PYTHON="python3"
  fi
  if [ "$MODE" = "baseline" ]; then
    "$PYTHON" "$ROOT/scripts/regression_fingerprint.py" snapshot \
      --db "$DB_PATH" \
      --output "$BASELINE_PATH"
  else
    if [ "$ALLOW_DATA_CHANGES" = "true" ]; then
      "$PYTHON" "$ROOT/scripts/regression_fingerprint.py" verify \
        --db "$DB_PATH" \
        --input "$BASELINE_PATH" \
        --allow-data-changes
    else
      "$PYTHON" "$ROOT/scripts/regression_fingerprint.py" verify \
        --db "$DB_PATH" \
        --input "$BASELINE_PATH"
    fi
  fi
}

if [ "$MODE" != "baseline" ] && [ "$MODE" != "verify" ]; then
  echo "Invalid mode: $MODE"
  echo "Usage: ./scripts/regression-gate.sh <baseline|verify> [--allow-data-changes]"
  exit 2
fi

echo "=== ResumeForge Regression Gate ($MODE) ==="
run_backend_e2e
run_backend_unit_tests
run_frontend_tests
run_frontend_build
run_api_smoke_if_up
write_or_verify_fingerprint
echo ""
echo "Regression gate passed."
