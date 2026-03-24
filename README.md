# ResumeForge

**Locally-run AI career coach** for job applications. You keep a bullet bank and skills bank, paste job descriptions, and the app recommends tailored bullets, a summary, and competencies—with ATS-style keyword scoring, hybrid hallucination checking (LLM + local NLI), and an HR-style review. All application data stays on your machine.

Optional: after setup, **Write resume to Google Docs** can create a formatted Google Doc on your Drive ([setup guide](GOOGLE_DOCS_EXPORT_SETUP.md)).

---

## Features

- **Bullet bank & skills bank** — Your verified experience; AI does not mutate the bank during generation.
- **JD-driven generation** — Extracts requirements, ranks relevance, tailors content per application.
- **ATS score** — Keyword coverage without an extra LLM call.
- **Checker** — LLM audit plus local entailment (NLI) scoring.
- **HR review** — Critical hiring-manager-style feedback on fit.
- **Versioning** — Save, compare, and revert application versions.

---

## Prerequisites

- **Python 3.12** (recommended; project targets 3.12 per stack docs)
- **Node.js 18+** and npm (for the Vite frontend)
- **Anthropic** and/or **OpenAI** API key for LLM features

---

## Quick start

1. **Clone** this repository.

2. **Environment**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set at least one of:
   - `ANTHROPIC_API_KEY`
   - `OPENAI_API_KEY`

3. **Run backend + frontend** (from repo root):
   ```bash
   ./run-dev.sh
   ```
   - API: [http://localhost:8000](http://localhost:8000) (health: `/health`)
   - App: [http://localhost:5173](http://localhost:5173) (Vite may use 5174 if 5173 is busy)

4. **First-time setup in the UI**  
   Open **Settings → Profile** and create your profile. Add bullets (manually or import CSV/Excel from the Profile section), then create an application and paste a job description.

> **Your data is local:** The database, model cache, logs, and API keys live under `data/` and `.env` on your machine and are **not** committed to git. Anyone who clones the repo starts with an empty app until they configure `.env` and add their own profile and banks.

---

## Docker (optional)

From the repo root (with `.env` present for API keys):

```bash
docker compose up --build
```

- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend: [http://localhost:8000](http://localhost:8000)

The compose file mounts `./data` into the backend container for SQLite and cached models.

---

## Project layout

```
resume-forge/
├── backend/          # FastAPI app, Alembic migrations, tests
├── frontend/         # React + Vite + TypeScript
├── data/             # Local only (gitignored): DB, NLI cache, logs, Google token
├── scripts/          # E2E tests, regression gate, health checks
├── run-dev.sh        # Local dev: backend + frontend
└── docker-compose.yml
```

---

## Documentation

| Doc | Purpose |
|-----|---------|
| [DEVELOPMENT.md](DEVELOPMENT.md) | Ports, scripts, tests, regression workflow |
| [GOOGLE_DOCS_EXPORT_SETUP.md](GOOGLE_DOCS_EXPORT_SETUP.md) | Optional Google OAuth + Docs export |
| [PROJECT_STATUS.md](PROJECT_STATUS.md) | Architecture, API summary, implementation status |
| [prd.md](prd.md) | Product requirements (reference) |

---

## Optional demo seed data

To load a **fictional** sample persona (Jordan Ellison) for testing APIs/UI, with the backend running:

```bash
./scripts/seed-test-data.sh
```

---

## License

Specify your preferred license by adding a `LICENSE` file to this repository (e.g. MIT).
