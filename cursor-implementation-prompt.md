# Cursor Implementation Prompt — ResumeForge

> **How to use:** Paste this prompt into Cursor's Composer (Agent mode) to kick off implementation. Ensure all spec documents are in your project root first.

> **Current state (March 2026):** Phases 1–6 are implemented. Before making changes, read **`PROJECT_STATUS.md`** — it describes the current architecture, what's done, key decisions (onboarding skipped, profile in Settings), and known fixes.

---

## File Placement

```
resumeforge/
├── PROJECT_STATUS.md       ← Read this first for current state
├── constitution.md
├── prd.md
├── prompt-spec-generation.md
├── prompt-spec-checker.md
├── prompt-spec-hr-reviewer.md
├── e2e-scenarios.md
└── .cursor/
    └── rules/
        └── 001-project-context.mdc
```

---

## Implementation Prompt

Paste the following into Cursor Composer:

---

You are building **ResumeForge**, a locally-run AI-powered resume builder. Read ALL of the following project documents before writing any code:

1. `constitution.md` — Project principles and decision framework
2. `prd.md` — Full product requirements (features, data model, API contracts, edge cases)
3. `prompt-spec-generation.md` — System prompt spec for the resume generation LLM call (two-phase JD extraction, XML tags)
4. `prompt-spec-checker.md` — System prompt spec for the hallucination checker (chain-of-thought, verified source framing, NLI coordination)
5. `prompt-spec-hr-reviewer.md` — System prompt spec for the HR reviewer (extracted JD requirements, critical tone)
6. `e2e-scenarios.md` — End-to-end test scenarios with sample data
7. `.cursor/rules/001-project-context.mdc` — Tech stack, architecture, directory structure, conventions

**Implementation order — build in this sequence:**

### Phase 1: Foundation
1. Set up the project structure per `001-project-context.mdc` (Docker Compose, backend, frontend scaffolding)
2. Create all SQLAlchemy models per PRD §5 (including ExtractedJDRequirements)
3. Create all Pydantic schemas per PRD §10
4. Set up the database with SQLite + migrations
5. Build the LLM provider abstraction (`providers/base.py`, `anthropic_provider.py`, `openai_provider.py`) with a common interface that accepts model name, system prompt, user message, and temperature — returns structured JSON. Support Anthropic's Citations API in the Anthropic provider.
6. Build the NLI scorer module (`verification/nli_scorer.py`): load `cross-encoder/nli-deberta-v3-base` on startup, expose a `score_pairs(source_texts, output_texts) -> List[float]` method
7. Build the ATS scorer module (`scoring/ats_scorer.py`): use spaCy `en_core_web_sm` for keyword extraction from JD, TF-IDF matching against resume content, expose `compute_score(jd_text, resume_content) -> ATSResult` with score, matched_keywords, missing_keywords

### Phase 2: Data Layer (Bank & Profile)
8. Build the Bullet Bank CRUD API: import (Excel/CSV with row-level validation per PRD §4), manual add/edit/delete, early_career flag
9. Build the AI-assisted resume parsing import: accept DOCX/PDF, send to LLM with a structured extraction prompt, return parsed results for user review before confirming import
10. Build the Skills Bank CRUD API: add/edit/delete skills with categories
11. Build the User Profile API: onboarding form, static prompt auto-generation, Settings edit
12. Build the Few-Shot Examples API: CRUD with default examples pre-populated
13. Build the Resume Template API: DOCX upload, font validation against whitelist, section parsing (AI-writable vs static pass-through)

### Phase 3: Generation Pipeline
14. Build the generation service with two-phase approach per `prompt-spec-generation.md`:
    - Phase 1: Extract JD requirements (explicit, implicit, skills, seniority signals) — store as ExtractedJDRequirements
    - Phase 2: Select and rewrite bullets matched against extracted requirements — store as ApplicationVersion with SelectedBullets and RelevanceRankings
    - All prompts use XML-tagged sections. Temperature 0.3.
15. Build the ATS keyword scoring endpoint: compute on generation results, return score + keywords. Expose a separate GET endpoint for real-time recalculation during curation.
16. Build the checker service per `prompt-spec-checker.md`:
    - LLM checker: chain-of-thought reasoning phase then structured JSON verdict. Temperature 0.0. Uses "verified source" / "candidate text" framing.
    - NLI scorer: run `nli_scorer.score_pairs()` in parallel with LLM checker
    - Combined flags: apply the LLM + NLI matrix (green/yellow/red) per checker spec §8
17. Build the HR reviewer service per `prompt-spec-hr-reviewer.md`: uses extracted JD requirements as evaluation checklist. Temperature 0.2.
18. Build the consistency check service: regenerate with temperature 0.5, compare bullet-by-bullet, flag divergences
19. Build the export service: inject final content into DOCX template using python-docx; PDF via WeasyPrint

### Phase 4: Application Management
20. Build the Application CRUD API: create, list (dashboard), update status, version history
21. Build the versioning system: auto-version on every save, version comparison, revert
22. Build the application dashboard endpoints: include HR score, ATS score, and "still active?" nudge logic (14+ days)

### Phase 5: Frontend
23. Build the onboarding flow: profile form, import choice (Excel template OR resume parsing), DOCX upload
24. Build the Bullet Bank management UI: table view, inline edit, Quick Add modal, Save to Bank action
25. Build the Skills Bank management UI
26. Build the Settings page: profile edit, static prompt editor, few-shot examples editor (weak→strong pairs), model + temperature configuration per task, provider selection (Claude/GPT-4o)
27. Build the Application Dashboard:
    - **Kanban view** (default): columns for Draft, Applied, Interview, Rejected. Cards show company, role, HR score, ATS score. Drag to change status.
    - **List view** (alternative): sortable table with same data. "Still active?" nudge badge on stale applications.
28. Build the Application Workspace:
    - **JD input**: free-text area with word count and short-JD warning (< 50 words)
    - **Generate button** with loading state showing "Extracting requirements..." then "Generating resume..."
    - **Curate Panel**: relevance ranking list with scores, AI selections highlighted, swap/add/remove. ATS score displayed prominently with missing keywords. Score updates in real-time as user swaps bullets. Condensed/expanded toggles per role. Competency category override toggles.
    - **Inline Editor** (TipTap): editable summary, bullets, competencies. Diff view (green/red). Source citation on hover. Checker flags in red. NLI confidence bars per bullet (green > 0.7, yellow 0.5-0.7, red < 0.5). Quick Add Bullet modal. Save to Bank button. Page length indicator with AI cut suggestions.
    - **Checker Results**: LLM pass/fail with chain-of-thought reasoning expandable. NLI score as confidence bar. Combined flag colours (green/yellow/red). Re-check button per bullet. Dismiss button.
    - **HR Report Panel**: collapsible. Score with category breakdown. Gap list with extracted JD requirements, resume status, matching bank bullets. Recommendation list with quick-swap action. Overall recommendation badge.
    - **Consistency Check**: optional button, clearly labelled as additional cost. Shows side-by-side comparison of divergent bullets.
    - **Export Panel**: DOCX/PDF buttons
    - **Version history** sidebar

### Phase 6: Integration & Polish
29. Wire frontend to backend APIs with typed API client
30. Add loading states, error handling, and toast notifications per PRD §8 edge cases
31. Docker Compose: configure volumes for SQLite, templates, exports, NLI model cache. Ensure `docker compose up` downloads the NLI model on first run and caches it.
32. Write E2E tests matching `e2e-scenarios.md` scenarios (including NLI-specific scenarios E2E-05, E2E-EC-05)

**Key rules to follow at all times:**

- **Constitution is the tiebreaker.** When PRD is ambiguous, check `constitution.md`. When constitution is silent, ask me.
- **Source tracing is non-negotiable.** Every output bullet MUST have a `source_bullet_id`. Every competency MUST trace to the skills bank.
- **AI suggests, user decides.** No auto-applying. Every AI output is a recommendation.
- **Strict validation on data entry.** Excel import rejects with per-row errors. DOCX rejects unsupported fonts. JD under 50 words warns.
- **All prompts use XML tags.** `<role>`, `<rules>`, `<bullet_bank>`, `<job_description>`, `<examples>`, etc. Load from `prompts/` directory.
- **Temperature is per-task.** Generation: 0.3. Checker: 0.0. HR Reviewer: 0.2. Resume parsing: 0.0. Configured in `config.py`.
- **Two-step generation.** Phase 1 extracts JD requirements (`generation_extract_v1.txt`) and persists them. Phase 2 tailors bullets (`generation_phase2_v1.txt`). Cold path: two sequential LLM calls; warm path (JD hash match): phase 2 only. Legacy `generation_v1.txt` combined single-call template is optional/reference.
- **Hybrid checker.** LLM chain-of-thought + local NLI scorer run in parallel. Results combined per the matrix in the checker spec.
- **ATS scoring is pure NLP.** spaCy + TF-IDF. No LLM call. Must update in < 500ms during curation.
- **Every save creates a version.** Not just generations — manual edits too.
- **The checker runs on the user's edited text**, not the AI's first draft.

Start with Phase 1 now. After completing each phase, confirm what was built and ask if I want to review before proceeding.

---

## Notes for the Developer (You)

- **API keys**: Set `ANTHROPIC_API_KEY` (required) and optionally `OPENAI_API_KEY` in a `.env` file.
- **NLI model**: The `cross-encoder/nli-deberta-v3-base` model (~500MB) downloads automatically on first run and is cached in the `data/models/` volume. First startup will take a few minutes.
- **spaCy model**: `en_core_web_sm` is installed in the Docker build step. No separate download needed.
- **First run**: After `docker compose up`, go through onboarding before generating.
- **Prompt iteration**: The `prompts/` directory files are your most important artefacts. They use XML tags and are loaded at runtime. Iterate on these as you test quality.
- **Model costs**: Opus generation + Opus review + Sonnet checker ≈ $0.40–0.60 per run. Consistency check doubles this. ATS scoring and NLI are free (local).
- **Key resources**:
  - Anthropic prompt engineering: `docs.anthropic.com/en/docs/build-with-claude/prompt-engineering/claude-prompting-best-practices`
  - Anthropic hallucination reduction: `docs.anthropic.com/claude/docs/minimizing-hallucinations`
  - Anthropic interactive tutorial: `github.com/anthropics/prompt-eng-interactive-tutorial`
  - Hallucination detection research: `github.com/EdinburghNLP/awesome-hallucination-detection`
  - Datadog hallucination detection: `datadoghq.com/blog/ai/llm-hallucination-detection/`
