# ResumeForge — Development Guide

> **For AI assistants / context:** Read `PROJECT_STATUS.md` first — it contains architecture, current state, and implementation details.

## Quick Start

```bash
# Run both backend and frontend with one command
./run-dev.sh
```

Or run separately:
```bash
# Backend (port 8000)
cd backend && ./run.sh

# Frontend (port 5173, proxies /api to backend)
cd frontend && npm run dev
```

## Ports

| Service | Port | Notes |
|---------|------|-------|
| Backend API | 8000 | Vite dev server proxies `/api` here |
| Frontend (Vite) | 5173 (or 5174 if busy) | `npm run dev` |
| Docker frontend | 3000 | Production build in container |

## Scripts

- **`./scripts/health-check.sh`** — Verifies backend and optional frontend are up
- **`./scripts/test-api.sh`** — Smoke tests core API endpoints (requires backend running)
- **`./scripts/clean-db.sh`** — Resets the SQLite database (stop backend first)
- **`cd backend && .venv/bin/python -m alembic upgrade head`** — Run DB migrations (required before e2e tests)
- **`./scripts/seed-test-data.sh`** — Seeds fictional PM test persona (Jordan Ellison): profile, 14 bullets, skills, few-shot examples, sample application. Requires backend running.
- **`./scripts/e2e_test.py`** — Full e2e API tests. Run: `cd backend && .venv/bin/python -m pytest ../scripts/e2e_test.py -v` (run migrations first if schema changed)
- **`cd backend && python -m pytest tests/ -v`** — Backend unit tests (Google Docs export route, export assembly helpers; isolated temp DB)
- **`./scripts/regression-gate.sh baseline`** — Captures pre-change baseline and runs required checks
- **`./scripts/regression-gate.sh verify`** — Runs required checks and verifies no unintended data regressions
- **`./scripts/regression_fingerprint.py`** — Low-level data fingerprinting utility used by the gate

## Logging

Backend logs to **stdout** (human-readable) and **rotating file** `data/logs/resumeforge.log` at the repo root (JSON, 10MB max, 3 backups).

- **Request logging**: Every request logs method, path, status, duration_ms.
- **LLM tracing**: Before/after each LLM call: provider, model, temperature, tokens, duration.
- **Service logging**: Generation, checker, HR reviewer log key stages (start, complete, errors).

To tail logs:
```bash
tail -f data/logs/resumeforge.log
```

## PDF Export

PDF export uses **WeasyPrint** (template-faithful) when system deps (Pango, Cairo) are available. Docker includes them. On macOS without Homebrew libs, it falls back to ReportLab (content-only, fixed layout).

For template-matching PDF on Mac: `brew install pango`, then restart the backend. The run script sets `DYLD_FALLBACK_LIBRARY_PATH` so the linker finds Homebrew libs.

## Environment

Copy `.env.example` to `.env` and add API keys:
```bash
cp .env.example .env
```

Never commit `.env` — it's in `.gitignore`.

## Project Documents

| Document | Purpose |
|----------|---------|
| `README.md` | User-facing overview, quick start, Docker, data privacy |
| `PROJECT_STATUS.md` | **Start here (dev).** Architecture, implementation status, gaps vs PRD (§13), quick reference |
| `AI_REVIEW_BRIEF.md` | Pipeline, prompts, schemas — for external AI / code review |
| `prd.md` | Product requirements |
| `phase-5-6-frontend-implementation.md` | Frontend build spec |
| `e2e-scenarios.md` | Test scenarios + sample data |
| `GOOGLE_DOCS_EXPORT_SETUP.md` | Google OAuth + “Write resume to Google Docs” setup and flow |
| `BASELINE_COMPARISON_PLAN.md` | Baseline vs tailored comparison — **read the top “Current architecture” block**; remainder is historical notes |

## Mandatory AI Regression Workflow

For all model-driven code changes:

1. Run **before editing**:
   ```bash
   ./scripts/regression-gate.sh baseline
   ```
2. Implement changes.
3. Run **after editing**:
   ```bash
   ./scripts/regression-gate.sh verify
   ```
4. If the gate fails, fix regressions and rerun until it passes.

If a task intentionally changes local DB data, use:

```bash
./scripts/regression-gate.sh verify --allow-data-changes
```
