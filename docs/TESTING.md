# ResumeForge Testing Guide

## Overview

| Layer | Location | Purpose |
|-------|----------|---------|
| Backend unit | `backend/tests/` | Services, utilities, route logic |
| Backend E2E | `scripts/e2e_test.py` | Full API flows with TestClient |
| Frontend unit | `frontend/src/**/*.test.{ts,tsx}` | Components and utilities |
| API smoke | `scripts/test-api.sh` | Live backend health checks |
| Regression gate | `scripts/regression-gate.sh` | Pre-commit / CI gate |

## Quick Reference

```bash
# Run everything (CI gate)
./scripts/regression-gate.sh verify

# Fast dev loop: unit tests only (~15s)
./scripts/run-tests.sh quick

# Backend only
./scripts/run-tests.sh backend

# Frontend only
./scripts/run-tests.sh frontend

# API smoke (backend must be running)
./scripts/run-tests.sh api
```

## Regression Gate

The regression gate (`./scripts/regression-gate.sh`) runs six steps:

1. **Backend E2E** — `scripts/e2e_test.py` against an isolated temp DB
2. **Backend unit** — `backend/tests/`
3. **Frontend unit** — Vitest
4. **Frontend build** — Vite production build
5. **API smoke** — curl checks (skipped if backend not on localhost:8000)
6. **Data fingerprint** — Compares DB state to `data/regression-baseline.json`

**Before edits:** Run `./scripts/regression-gate.sh baseline` to capture current DB state.

**After edits:** Run `./scripts/regression-gate.sh verify`.

Use `--allow-data-changes` when you intentionally changed data (e.g. seed scripts).

## Backend Tests

### Unit tests

```bash
cd backend && .venv/bin/python -m pytest tests/ -v
```

- **test_resume_writer_service.py** — Export assembly, HTML generation, block tag stripping
- **test_export_route.py** — Export preview, Google Docs mocks
- **test_qa_generator_service.py** — Q&A classifier, evidence mapping
- **test_generation_early_career.py** — Early career injection logic
- **test_jd_extraction_normalize.py** — `normalize_extracted_requirements` validation

### E2E tests

```bash
cd backend && .venv/bin/python -m pytest ../scripts/e2e_test.py -v
```

Uses FastAPI TestClient; copies `data/resumeforge.db` to a temp DB (never mutates live data).

**Manifest:** See the TEST MANIFEST comment at top of `scripts/e2e_test.py`.

## Frontend Tests

```bash
cd frontend && npm run test
```

- **Vitest** — Component and utility tests
- **React Testing Library** — For component tests
- **Watch mode** — Omit `--run` for watch mode during development

## API Smoke Test

Requires backend running on `http://localhost:8000`:

```bash
./scripts/test-api.sh
```

Covers: health, config, profile, applications, bullet-bank, few-shot, model-config, Google auth, skills, versions, export-preview (when apps/versions exist).

## Adding Tests

### Backend unit

- Add `test_*.py` in `backend/tests/` or extend existing files
- Use `pytest` fixtures for DB sessions, TestClient
- Mock external APIs (Anthropic, OpenAI, Google) via `monkeypatch` or `patch`

### E2E

- Add tests in `scripts/e2e_test.py`
- Update the TEST MANIFEST comment at the top
- Ensure tests are isolated (create own apps/bullets, don’t rely on shared state)

### Frontend

- Add `*.test.ts` or `*.test.tsx` next to the module
- Use `@testing-library/react` for components
- Use `vitest` for utilities
