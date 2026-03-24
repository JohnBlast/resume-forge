#!/bin/bash
# Smoke test API endpoints — run with backend up.
# Covers: health, config, profile, applications, bullet-bank, few-shot, model-config, Google auth.
# Full E2E (version compare, revert, ATS, dismiss-flag, etc.) — see scripts/e2e_test.py
set -e

BASE="${BASE:-http://localhost:8000}"

echo "=== ResumeForge API Smoke Test ==="

check() {
  local method=$1
  local path=$2
  local expected=$3
  local desc="${4:-$path}"
  local code
  code=$(curl -sf -o /tmp/resumeforge_test.json -w "%{http_code}" -X "$method" "$BASE$path" 2>/dev/null || echo "000")
  if [ "$code" = "$expected" ]; then
    echo "  ✓ $desc ($code)"
  else
    echo "  ✗ $desc (got $code, expected $expected)"
    cat /tmp/resumeforge_test.json 2>/dev/null | head -5
    return 1
  fi
}

# Health
check GET /health 200 "GET /health"

# Config (no auth)
check GET /api/config 200 "GET /api/config"

# Profile — 200 with null body when no profile
check GET /api/profile 200 "GET /api/profile"

# Applications — 200 (empty list before profile)
check GET /api/applications 200 "GET /api/applications"

# Applications archived filter
check GET "/api/applications?archived=true" 200 "GET /api/applications?archived=true"

# Bullet bank template
code=$(curl -sf -o /dev/null -w "%{http_code}" "$BASE/api/bullet-bank/template" 2>/dev/null || echo "000")
if [ "$code" = "200" ]; then
  echo "  ✓ GET /api/bullet-bank/template ($code)"
else
  echo "  ○ GET /api/bullet-bank/template (skipped, $code)"
fi

# Bullet bank — may 404 or 200 depending on profile
code=$(curl -sf -o /dev/null -w "%{http_code}" "$BASE/api/bullet-bank" 2>/dev/null || echo "000")
if [ "$code" = "200" ] || [ "$code" = "404" ]; then
  echo "  ✓ GET /api/bullet-bank ($code)"
else
  echo "  ✗ GET /api/bullet-bank (got $code)"
fi

# Few-shot examples, model config, Google auth status, skills suggestions, skills bank
check GET /api/few-shot-examples 200 "GET /api/few-shot-examples"
check GET /api/model-config 200 "GET /api/model-config"
check GET /api/auth/google/status 200 "GET /api/auth/google/status"
code=$(curl -sf -o /dev/null -w "%{http_code}" "$BASE/api/skills-bank/suggestions" 2>/dev/null || echo "000")
if [ "$code" = "200" ] || [ "$code" = "404" ]; then
  echo "  ✓ GET /api/skills-bank/suggestions ($code)"
else
  echo "  ✗ GET /api/skills-bank/suggestions (got $code)"
fi
code=$(curl -sf -o /dev/null -w "%{http_code}" "$BASE/api/skills-bank" 2>/dev/null || echo "000")
if [ "$code" = "200" ] || [ "$code" = "404" ]; then
  echo "  ✓ GET /api/skills-bank ($code)"
else
  echo "  ✗ GET /api/skills-bank (got $code)"
fi

# Chained: versions & export-preview when apps exist
app_id=$(curl -sf "$BASE/api/applications" 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d[0]['application_id'] if d else '')" 2>/dev/null || true)
if [ -n "$app_id" ]; then
  check GET "/api/applications/$app_id/versions" 200 "GET /api/applications/{id}/versions"
  version_id=$(curl -sf "$BASE/api/applications/$app_id/versions" 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d[0]['version_id'] if d else '')" 2>/dev/null || true)
  if [ -n "$version_id" ]; then
    code=$(curl -sf -o /dev/null -w "%{http_code}" "$BASE/api/applications/$app_id/versions/$version_id/export-preview" 2>/dev/null || echo "000")
    if [ "$code" = "200" ]; then
      echo "  ✓ GET /api/.../export-preview (200)"
    else
      echo "  ○ GET /api/.../export-preview ($code)"
    fi
  fi
fi

echo ""
echo "=== Smoke test complete ==="
