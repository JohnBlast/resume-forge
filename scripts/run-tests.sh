#!/bin/bash
# Convenience script to run test suites. Use regression-gate.sh for CI/pre-commit.
#
# Usage: ./scripts/run-tests.sh [suite]
# Suites:
#   quick  - Backend unit + frontend unit (fast, ~15s)
#   backend - Backend e2e + backend unit
#   frontend - Frontend unit + frontend build
#   api     - API smoke only (requires backend on localhost:8000)
#   full   - Same as regression-gate verify (default)
#
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SUITE="${1:-full}"

run_backend_unit() {
  (cd "$ROOT/backend" && .venv/bin/python -m pytest tests/ -q)
}

run_backend_e2e() {
  (cd "$ROOT/backend" && .venv/bin/python -m pytest ../scripts/e2e_test.py -q)
}

run_frontend_unit() {
  (cd "$ROOT/frontend" && npm run test -- --run)
}

run_frontend_build() {
  (cd "$ROOT/frontend" && npm run build)
}

run_api_smoke() {
  "$ROOT/scripts/test-api.sh"
}

run_regression_gate() {
  "$ROOT/scripts/regression-gate.sh" verify
}

case "$SUITE" in
  quick)
    echo "=== Quick tests (backend unit + frontend unit) ==="
    run_backend_unit
    run_frontend_unit
    ;;
  backend)
    echo "=== Backend tests (e2e + unit) ==="
    run_backend_e2e
    run_backend_unit
    ;;
  frontend)
    echo "=== Frontend tests (unit + build) ==="
    run_frontend_unit
    run_frontend_build
    ;;
  api)
    echo "=== API smoke (backend must be running) ==="
    run_api_smoke
    ;;
  full)
    run_regression_gate
    ;;
  *)
    echo "Unknown suite: $SUITE"
    echo "Usage: $0 [quick|backend|frontend|api|full]"
    exit 2
    ;;
esac

echo ""
echo "Tests passed."
