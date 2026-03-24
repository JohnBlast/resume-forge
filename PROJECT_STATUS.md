# ResumeForge — Project Status

**Last updated:** March 2026  
**Purpose:** Context document for AI assistants (Cursor, Claude, etc.) to get up to speed on the current state of the project.

> **See [§12 Implementation Status](#12-implementation-status-vs-prd) and [§13 Gaps vs PRD](#13-gaps-vs-prd)** for what's done vs missing.

---

## 1. What Is ResumeForge?

ResumeForge is a **locally-run, single-user** AI **career coach** for job applications. The user maintains a Bullet Bank and Skills Bank, pastes job descriptions, and an AI pipeline recommends the strongest bullets, a tailored summary, and skills/competencies for that role — with hallucination checking (LLM + NLI), ATS-style keyword coverage, and HR review. Primary output remains in-app (copy from UI). **Optional:** after OAuth setup, **Write resume to Google Docs** creates a formatted Google Doc on the user’s Drive (see `GOOGLE_DOCS_EXPORT_SETUP.md`). There is no DOCX/PDF template export in-app. All app data stays local except Google API calls for that feature. No cloud hosting, no multi-user app auth.

**Key docs:** `prd.md` (full requirements), `constitution.md` (principles), `e2e-scenarios.md` (test scenarios), `GOOGLE_DOCS_EXPORT_SETUP.md` (Google export).

---

## 2. Tech Stack

| Layer | Stack |
|-------|-------|
| Backend | FastAPI, SQLAlchemy (async), SQLite, Pydantic v2 |
| LLM | Anthropic (Claude), OpenAI — configurable per task |
| NLP | spaCy (`en_core_web_sm`), NLI (`cross-encoder/nli-deberta-v3-base`) |
| Frontend | React, Vite, TypeScript, Tailwind CSS |
| State | TanStack Query (API), Zustand (UI/editor) |
| Editor | TipTap (summary editing in application workspace), @hello-pangea/dnd (Kanban) |
| Export | **Google Docs** (optional): OAuth + `POST .../export-to-docs`; see `GOOGLE_DOCS_EXPORT_SETUP.md` |

**Local dev:** `./run-dev.sh` — backend on 8000, frontend on 5173 (or 5174 if 5173 is busy). Vite proxies `/api` to backend.

---

## 3. Architecture Overview

```
resume-forge/
├── backend/                 # FastAPI app
│   ├── app/
│   │   ├── main.py         # App entry, CORS, routes
│   │   ├── config.py       # Settings, model/temp per task
│   │   ├── database.py     # Async SQLAlchemy engine
│   │   ├── routes/         # API route modules
│   │   ├── services/       # Business logic
│   │   ├── models/         # SQLAlchemy ORM
│   │   ├── schemas/        # Pydantic request/response
│   │   ├── providers/      # LLM (Anthropic, OpenAI)
│   │   ├── verification/   # NLI scorer, combined flags
│   │   ├── scoring/        # ATS keyword scorer
│   │   └── prompts/        # Generation, checker, HR reviewer prompts
│   └── run.sh
├── data/                   # SQLite DB, models cache, logs (gitignored)
├── backend/data/           # Google OAuth credentials.json only (gitignored)
├── frontend/
│   └── src/
│       ├── App.tsx         # Routes, profile gate
│       ├── api/            # Typed API client (axios)
│       ├── hooks/          # TanStack Query hooks
│       ├── components/     # React components
│       ├── stores/         # Zustand
│       ├── types/          # TS types (mirror backend schemas)
│       └── utils/
├── scripts/
│   ├── clean-db.sh         # Reset SQLite DB
│   ├── e2e_test.py        # Full API e2e tests (pytest)
│   ├── health-check.sh    # Backend/frontend health
│   └── test-api.sh        # Smoke test (curl)
├── run-dev.sh
├── docker-compose.yml      # Prod-style (optional)
└── .env                    # API keys (ANTHROPIC_API_KEY, OPENAI_API_KEY)
```

---

## 4. Key Design Decisions

### Onboarding Skipped

- **No onboarding wizard.** The app always shows the main shell. On first load, if no profile exists, the user is redirected to **Settings → Profile**.
- Profile creation/editing, Import Bullets, and Skills are consolidated in **Settings → Profile** (no resume template upload). The old onboarding components remain in the codebase but are **unused** in normal routing.

### Profile as Gate

- App shows main UI only when a profile exists OR when on `/settings`.
- Without profile: redirect to `/settings`. User creates profile in Settings → Profile.
- `useProfile` has an 8s timeout and `retry: false` so the app never hangs if the backend is down.

### Single User

- One profile per app: `PROFILE_ID = "profile_default"` in backend.
- No authentication. No multi-tenancy.

### Pydantic ORM Mode

- All response schemas that receive SQLAlchemy ORM objects must have `model_config = ConfigDict(from_attributes=True)`. Without this, `model_validate(orm_obj)` fails with `model_type` validation error.
- Fixed for: `UserProfileResponse`, `ApplicationResponse`, `FewShotExampleResponse`, `SkillsBankEntryResponse`, `BulletBankEntryResponse`.

---

## 5. Backend API Summary

| Prefix | Endpoints |
|--------|-----------|
| `GET /health` | Health check |
| `GET /api/config` | Frontend config (`product_mode: career_coach`) |
| `GET/POST/PUT /api/profile` | Profile CRUD |
| `POST/DELETE /api/profile/baseline` | Upload or remove **global** baseline resume (PDF/DOCX); one per profile |
| `GET/POST/GET/:id/PUT/:id/DELETE/:id /api/bullet-bank` | Bullet bank CRUD |
| `POST /api/bullet-bank/import` | Excel/CSV import |
| `GET /api/bullet-bank/template` | Download CSV template |
| `GET/POST/GET/:id/PUT/:id/DELETE/:id /api/skills-bank` | Skills bank CRUD |
| `GET/POST/GET/:id/PUT/:id/DELETE/:id /api/few-shot-examples` | Few-shot CRUD |
| `GET/POST/GET/:id/PUT/:id/DELETE/:id /api/applications` | Application CRUD |
| `POST /api/applications/:id/generate` | JD extraction (if JD changed) + tailoring LLM; warm path skips extraction |
| `POST /api/applications/:id/extract` | Standalone JD extraction (same prompt as generate cold-path step) |
| `POST /api/feedback/events` | Optional analytics / decision-layer events (`event_type` + JSON `payload`) |
| `GET/POST/GET/:id /api/applications/:id/versions` | Version list, manual save |
| `POST /api/applications/:id/versions/from/:sid/revert` | Revert to version |
| `GET /api/applications/:id/versions/compare` | Compare two versions |
| `GET/POST /api/applications/:id/versions/:vid/...` | Version detail, checker, HR review, improve-bullet |
| `GET /api/applications/:id/versions/:vid/ats-score` | ATS keyword score |
| `POST /api/applications/:id/versions/:vid/check` | Hallucination checker |
| `POST /api/applications/:id/versions/:vid/review` | HR reviewer |
| `POST /api/applications/:id/versions/:vid/consistency-check` | Dual-gen comparison |
| `POST /api/applications/:id/versions/:vid/improve-bullet` | AI bullet improvement |
| `POST /api/applications/:id/versions/:vid/add-bullet-from-gap` | Append HR-suggested bank bullet; copies HR report to new version |
| `POST /api/applications/:id/versions/:vid/verify-gap-addressed` | Optional LLM: bullet vs JD gap requirement |
| `POST /api/applications/:id/versions/:vid/bullets/:bid/dismiss-flag` | Dismiss checker flag |
| `GET /api/auth/google` | Start OAuth (returns `authorization_url`) |
| `GET /api/auth/google/callback` | OAuth redirect (saves token) |
| `GET /api/auth/google/status` | Whether `credentials.json` + token are present |
| `POST /api/auth/google/disconnect` | Delete stored OAuth token file |
| `POST /api/applications/:id/versions/:vid/export-to-docs` | Assemble from version + create Google Doc; sets `export_doc_url` on version (no LLM) |
| `POST /api/applications/:id/versions/:vid/baseline-comparison` | HR + ATS on profile baseline text vs **saved** tailored version; persists snapshot on application |

---

## 5b. LLM Usage Summary

| Feature | LLM Calls | Trigger | Notes |
|--------|-----------|---------|-------|
| **Generation** | 1–2 | User (Generate) | **Cold path:** extraction LLM (`generation_extract_v1.txt`) then tailoring LLM (`generation_phase2_v1.txt`). **Warm path:** one tailoring LLM if stored JD hash matches. Responses merge `extracted_jd_requirements` from DB. |
| **Extract JD (standalone)** | 1 | User | Same extraction step as generate cold path; `POST .../extract` |
| **Checker** | 1 | User (Check) | Hallucination audit + local NLI scoring (hybrid) |
| **HR Reviewer** | 1 | User | Skeptical hiring manager roleplay |
| **Bullet Improvement** | 1 per bullet | User | Per-bullet rewrite |
| **Verify Gap Addressed** | 1 | User (optional) | Does bullet text address JD gap? |
| **Add Sample Bullets** | 1 | User | Bullet bank → generate sample bullets |
| **Consistency Check** | 1 full generation | User | Dual-gen comparison; re-runs `generate()` with temp 0.5 |
| **Baseline comparison** | 2 HR | User (Run / Re-run) | `run_reviewer_on_text` (baseline) + `run_reviewer` (tailored); ATS is NLP-only |

**Non-LLM features:** ATS score (spaCy + TF-IDF), skills suggestions (pre-built static list), export preview / Google Docs (assembly from version data), profile static prompt regenerate (template fill).

**Unused config:** `resume_parse_*` in `config.py` exists but is not wired — no DOCX/resume LLM parsing implemented. Bullet import uses Excel/CSV parsing only.

---

## 6. Frontend Routes & Components

| Path | Component | Notes |
|------|-----------|-------|
| `/` | Dashboard | Kanban + List views, create application |
| `/bullet-bank` | BulletBankPage | Table, add/edit, import modal |
| `/skills-bank` | SkillsBankPage | Categories, add skills |
| `/settings` | SettingsPage | Tabs: Profile, Static Prompt, Few-Shot, Integrations (Google), Model Config |
| `/applications/:id` | ApplicationWorkspaceLayout | Sub-nav: Recommendations + **Start HR review** (button) / **HR fit (score)** tab; `/hr-review`: dashboard (score, verdict, categories, Start/Re-do) + **Issues** | **Action & recommendations** columns |
| `/settings` (no profile) | Redirect target | User creates profile here |

**Settings → Profile** contains: full profile form (create/update), **global baseline resume** upload/remove (PDF/DOCX, optional), Import Bullets (Excel/CSV only), Skills. Shown only when profile exists for Import/Skills sections. Per application, **JD** includes a **Compare to baseline resume** toggle (links to Settings when no file); comparison uses the profile file + saved version only.

---

## 7. Data Model (SQLAlchemy)

- **UserProfile** — single user config, static prompt; optional `baseline_original_filename`, `baseline_file_path`, `baseline_extracted_text` (global baseline resume)
- **BulletBankEntry** — company, job_title, date_range_start/end, start_month/year, end_month/year, bullet_text, early_career. Positions sorted by company then by end date (most recent first) to support promotions and role moves.
- **SkillsBankEntry** — skill_name, category
- **FewShotExample** — weak_bullet, strong_bullet
- **Application** — company_name, role_title, status, jd_text, dynamic_prompt; `use_baseline_comparison` (toggle), `baseline_comparison_snapshot` (last comparison JSON)
- **ApplicationVersion** — summary, selected_bullets, competencies, trigger
- **ExtractedJDRequirements** — explicit, implicit, key_skills, seniority_signals
- **SelectedBullet** — source_bullet_id, rewritten_text, display_mode
- **RelevanceRanking** — bullet_id, relevance_score, selected_by_ai
- **HRReport** — score, gaps, recommendations

---

## 8. Known Fixes Applied

1. **Pydantic `from_attributes`** — All response schemas that use `model_validate(orm_obj)` have `model_config = ConfigDict(from_attributes=True)`.
2. **Few-shot `scalar_one_or_none`** — `ensure_defaults()` in `few_shot_service.py` used to raise `MultipleResultsFound` when multiple examples existed. Fixed by adding `.limit(1)` to the existence check query.
3. **Profile fetch timeout** — `useProfile` uses 8s timeout and `retry: false` so the app doesn’t hang if backend is down.
4. **Vite proxy** — `/api` proxies to `http://localhost:8000` (port 8001 was wrong in some configs).
5. **Template download** — Filename fixed to `.csv` (was `.xlsx` for CSV endpoint).

---

## 9. Database

- **Path:** `data/resumeforge.db` (SQLite, at repo root)
- **Reset:** `./scripts/clean-db.sh` (stop backend first; recreates schema)
- **Migrations:** Alembic; `alembic upgrade head` in `backend/run.sh`

---

## 10. Testing

| Test | Command | Notes |
|------|---------|-------|
| Regression gate | `./scripts/regression-gate.sh baseline` then `verify` | Full gate: backend e2e, unit tests, frontend tests, build, API smoke, data fingerprint |
| E2E API | `cd backend && python3 -m pytest ../scripts/e2e_test.py -v` | Uses TestClient; no running server |
| Smoke | `./scripts/test-api.sh` | Requires backend on 8000 |
| Health | `./scripts/health-check.sh` | Backend + optional frontend |

**Regression gate (6 steps):** (1) Backend e2e, (2) Backend unit tests, (3) Frontend unit tests (Vitest), (4) Frontend build, (5) API smoke, (6) Data fingerprint. Use `--allow-data-changes` for intentional data mutation.

**E2E coverage:** health, config, profile create/update, application CRUD, **reorder**, bullet bank CRUD, **CSV import**, skills bank CRUD, **few-shot full CRUD**, versions (manual save, compare, revert), ATS score, dismiss checker flag, add-bullet-from-gap validation, archive/delete, **model config get/update/reset**, static prompt, Google export, export preview (early careers, strong tags).

**Frontend tests:** Vitest + React Testing Library; `npm run test -- --run` in `frontend/`. Covers: `cn()` utility; **ApplicationCard** (Processing vs Regenerating badge, generation/operation/mutation states); **ListView** (same badge logic in status column).

---

## 11. Environment

- **`.env`** — `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, optionally `DATABASE_URL`
- **Backend ports:** 8000 (API)
- **Frontend ports:** 5173 (dev), 3000 (Docker)
- **"Address already in use"** — Port 8000 is taken. Kill the process (`lsof -i :8000`, then `kill -9 <PID>`) or stop `run-dev.sh`.

---

## 12. Implementation Status vs PRD

| Area | Status |
|------|--------|
| Profile API | Done |
| Bullet Bank CRUD + Import | Done |
| Skills Bank CRUD | Done |
| Few-Shot CRUD | Done |
| Resume template / export | **Removed** (career coach) |
| Application CRUD | Done |
| Versioning (list, save, revert, compare) | Done |
| Generation (two-phase) | Done |
| ATS scoring | Done |
| Checker (LLM + NLI) | Done |
| HR Reviewer | Done |
| Consistency check | Done |
| Copy-to-clipboard recommendations UI | Done |
| Save to Bank from coaching bullet row | Done |
| AI-assisted bullet improvement | Done |
| Source citation on hover, checker flags inline, NLI bars | Done |
| Dismiss checker flag | Done |
| Consistency Check UI tab | Done |
| JD short warning (< 50 words) | Done |
| "Still active?" nudge (14+ days) | Done |
| Assessment sidebar (ATS, HR, verification) | Done |
| Baseline vs tailored comparison (profile baseline + per-app toggle) | Done |
| Onboarding | Skipped — moved to Settings → Profile |
| **HR recommendations quick-swap** | **Partial** — Address gaps panel + add-from-gap API; curate one-click from drawer |
| **AI cut suggestions (when over page limit)** | **Gap** |
| **Re-check single bullet only** | **Gap** |
| **Tracked changes (diff vs source)** | **Partial** — per-bullet Diff view in recommendations editor + As-is analysis panel; PRD “accept/revert” not implemented |
| **Keyboard shortcuts** | **Gap** |
| Responsive (below 1280px) | Partial |
| Frontend unit tests | Minimal (utils; `npm run test -- --run`) |
| E2E UI tests | None (API e2e only) |

---

## 13. Gaps vs PRD

These items are specified in the PRD or e2e-scenarios but are **not implemented**. Prioritized by user impact.

### High impact (core workflow)

| Gap | PRD / E2E reference | Current state |
|-----|---------------------|---------------|
| **HR quick-swap** | "quick-swap bullets from recommendations without returning to curate step" | HR report shows gaps and recommendations; user must manually open Curate panel and swap bullets. No one-click "Add this bullet" from a recommendation. |
| **AI cut suggestions** | "offer AI-assisted cut suggestions when over the page limit" (E2E-11) | Page indicator warns when over limit; no "AI suggest cuts" action or ranked suggestions. |
| **Re-check single bullet** | "Re-run on individual bullets only when manually requested" (E2E-EC-03) | Checker runs on full version only. No per-bullet re-check after editing a flagged bullet. |

### Medium impact (UX polish)

| Gap | PRD / E2E reference | Current state |
|-----|---------------------|---------------|
| **Tracked changes** | "show tracked changes per bullet: diff against source (additions green, removals red strikethrough)" | **Diff** tab + As-is analysis panel use word-level diff (green additions, red strikethrough removals). Accept/revert per bullet still a gap. |
| **HR recommendations links** | "actionable recommendations link to the relevant bullet or section" | Recommendations listed as text; no links to jump to editor or curate. |
| **Keyboard shortcuts** | PRD mentions editor shortcuts | None implemented. |

### Lower priority / edge cases

| Gap | PRD / E2E reference | Current state |
|-----|---------------------|---------------|
| **JD > 5000 words truncation** | "Truncate to first 5000 words with warning" | Not implemented; long JDs may hit context limits. |
| **NLI unavailable fallback** | "LLM checker runs solo. Warning: NLI verification unavailable" | Behavior under NLI failure not explicitly tested. |
| **Static pass-through labels** | "display static pass-through sections with 'AI will not modify' labels" | Template parsing exists; UI labeling of static sections may be partial. |
| **Frontend unit tests** | Best practice | None. |
| **E2E UI tests** | Best practice | API e2e only (`scripts/e2e_test.py`). |

---

## 14. Quick Reference for AI Assistants

- **Adding a new API route:** Add route in `backend/app/routes/`, wire in `main.py`. Add schema in `backend/app/schemas/` with `from_attributes=True` if returning ORM objects.
- **Adding a new page:** Add route in `App.tsx`, add component, add nav link in `Sidebar.tsx`.
- **Fixing Pydantic validation on ORM:** Ensure schema has `model_config = ConfigDict(from_attributes=True)`.
- **Profile-dependent flows:** Check `useProfile().data`; if null, redirect to Settings or show create form.
- **Running tests:** `./scripts/clean-db.sh` then `cd backend && python3 -m pytest ../scripts/e2e_test.py -v`.

---

## 15. Related Documents

| Document | Purpose |
|----------|---------|
| `prd.md` | Full product requirements |
| `constitution.md` | Principles, tiebreaker |
| `phase-5-6-frontend-implementation.md` | Frontend build spec |
| `cursor-implementation-prompt.md` | Cursor kickoff prompt |
| `AI_REVIEW_BRIEF.md` | Pipeline, prompts, output schemas for review |
| `e2e-scenarios.md` | Manual e2e scenarios + sample data |
| `prompt-spec-*.md` | LLM prompt specs |
| `DEVELOPMENT.md` | Dev quick start, scripts |
| `BASELINE_COMPARISON_PLAN.md` | Baseline feature: **authoritative summary at top**; body is historical design notes |
