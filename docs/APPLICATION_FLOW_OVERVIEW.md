# ResumeForge — Application Flow Overview

**Purpose:** End-to-end description of user flows, backend behavior, and UI states for review and improvement. Intended for another model to validate, suggest improvements, and identify gaps.

**Last updated:** March 2026

---

## 1. Product Summary

ResumeForge is a locally-run, single-user AI career coach. The user maintains a **Bullet Bank** and **Skills Bank**, pastes job descriptions, and an AI pipeline recommends tailored bullets, summary, and competencies. Output stays in-app (copy from UI); optional Google Docs export exists. No DOCX/PDF template export. All data local except LLM and optional Google API calls.

---

## 2. High-Level User Journey

```
Dashboard (Kanban/List) → Create Application → Enter JD + Company Profile
    → Generate (LLM) → Resume Analysis (Recommendations) → [Optional] Baseline Comparison (ATS only)
    → [Optional] HR Fit Review (manual, separate tab) → [Optional] Checker, Consistency, Q&A, Export
```

---

## 3. Application Workspace Structure

| Route | Component | Role |
|-------|-----------|------|
| `/applications/:id` (index) | ApplicationRecommendationsPage | Main content: JD input (collapsible), baseline comparison banner, coaching editor, assessment sidebar |
| `/applications/:id/hr-review` | ApplicationHRReviewPage | HR fit dashboard; user picks tailored or baseline resume and manually triggers HR review |
| `/applications/:id/preview` | ApplicationExportPreviewPage | Print-friendly preview; Google Docs export |
| `/applications/:id/qa` | QAGeneratorPage | Q&A generation (requires HR report first) |

---

## 4. Core Flow: JD Input & Generation

### 4.1 JD Input (Collapsible Panel)

- **Job Description** (required): Textarea; word count shown; warning if &lt; 50 words
- **Company Profile** (optional): Brief context about employer (culture, products)
- **Dynamic Prompt** (optional): Per-application instructions (e.g. emphasize leadership, avoid terms)
- **Generation mode**: Conservative / Balanced / Aggressive (default: Balanced)
- **Use existing resume as reference**: Toggle. When on, generation uses the profile baseline resume as context. Comparison runs automatically after generate (ATS + JD coverage only — no HR).

**Copy:** *"Your uploaded resume will be used as context during generation to produce a better-tailored result. After generating, both resumes will be automatically analyzed and compared so you can decide which one to use."*

### 4.2 Generate Button

- **Trigger:** User clicks Generate (or Regenerate with confirmation if version exists)
- **Backend:** `POST /api/applications/:id/generate` → `generation_service.generate()`
- **Behavior:**
  - Persists `jd_text`, `dynamic_prompt`, `company_profile` on Application
  - **Cold path:** JD extraction LLM (`generation_extract_v1.txt`) persists `ExtractedJDRequirements`, then tailoring LLM (`generation_phase2_v1.txt`) with `{pre_extracted_json}` (no raw JD in tailoring prompt).
  - **Warm path:** If `source_jd_hash` matches current JD, skip extraction — **one** tailoring LLM call only.
  - If `use_baseline_comparison` and profile has baseline file: injects `<baseline_resume>` block with BA-1–BA-6 rules into prompt
  - Creates new `ApplicationVersion` with summary, selected_bullets, competencies
  - Computes ATS score (spaCy + TF-IDF, no LLM)
  - Clears `baseline_comparison_snapshot` and `selected_resume_source` on Application (new version = fresh comparison)
- **LLM:** 1 (warm) or 2 sequential (cold): extraction + tailoring

---

## 5. Baseline Resume Flow

### 5.1 Setup (One-Time)

- **Settings → Profile:** Upload baseline resume (PDF/DOCX). Stored per profile; text extracted and saved.
- **Per Application:** Toggle "Use existing resume as reference" in JD input panel.

### 5.2 Automatic Comparison (ATS + JD Coverage Only)

- **When:** After generation completes, if `use_baseline_comparison` is on and profile has baseline file.
- **Trigger:** Frontend `ApplicationWorkspaceLayout` effect detects `!app.baseline_comparison_snapshot` + `hasBaseline` + `currentVersionId` → calls `POST .../baseline-comparison`.
- **Backend:** `baseline_comparison_service.run_baseline_comparison()` — **no HR LLM calls**
  - ATS scoring on baseline text and tailored text (spaCy + TF-IDF)
  - Resume stats: word count, char count, line count for each
  - JD requirement coverage heuristic: for each extracted requirement line, checks whether significant tokens appear in resume text (baseline vs tailored)
  - Verdict: `use_tailored` | `use_baseline` | `close_call` based on ATS diff, keyword gain/loss, JD requirement wins
- **Output:** Snapshot persisted on `Application.baseline_comparison_snapshot`

### 5.3 Baseline Comparison Banner (Recommendations Page)

- **When snapshot exists:** Shows verdict, reasons, side-by-side ATS scores, resume stats, "Use tailored" / "Use baseline" buttons
- **User selection:** Persists `selected_resume_source` on Application
- **Lock:** If user picks "Use baseline", editing is disabled; lock banner with "Switch to tailored"
- **Detailed comparison (expandable):**
  - Resume size (words, chars, lines) per side
  - Structured JD requirements: stronger in tailored only, stronger in baseline only, weak in both (lists)
  - ATS score diff
  - Shared JD keywords
  - New in tailored / only in baseline (keyword lists)
  - Missing vs JD pool for each resume (side-by-side)

### 5.4 HR Fit Tab (Separate, Manual)

- HR review is **not** part of the automatic comparison
- User must go to **HR fit** tab and manually click to run review on tailored or baseline
- `POST .../review` (tailored) or `POST .../review-baseline` (baseline) — each is a separate LLM call

---

## 6. HR Fit Flow

- **Location:** `/applications/:id/hr-review`
- **Trigger:** User manually clicks "Start HR review" or "Re-do" on the HR fit tab
- **Source toggle:** Tailored resume vs baseline resume (when baseline UI enabled)
- **Backend:** `run_reviewer()` or `run_reviewer_on_text()` — 1 LLM call each
- **Output:** HRReport persisted; `latest_hr_score` on Application; gaps, recommendations, category scores
- **Q&A tab:** Unlocked only after HR report exists

---

## 7. Other Features (Manual Triggers)

| Feature | Trigger | LLM? | Notes |
|---------|---------|------|-------|
| **Checker** | Sidebar → Checker panel | Yes (1) | Hallucination audit + local NLI |
| **Consistency check** | Sidebar → Consistency panel | Yes (1 full gen) | Dual-gen with temp 0.5, compare |
| **ATS score** | Auto after generate; also queried for sidebar | No | spaCy + TF-IDF |
| **Improve bullet** | Per-bullet in editor | Yes (1 per bullet) | AI rewrite |
| **Add bullet from gap** | HR report recommendation | No (uses existing data) | Appends bank bullet to version |
| **Q&A generation** | Q&A tab (after HR) | Yes | Answers for interview prep |
| **Export to Google Docs** | Preview page | No | Assembles from version |

---

## 8. Loading & Lock States

- **Generation in progress:** Main overlay; "Analyzing job description…", "Matching your bullets…", etc.
- **Checker / Review / Consistency in progress:** Same overlay; "Evaluating fit…", etc.
- **Baseline comparison in progress:** Separate indigo banner; "Comparing resumes (ATS)…" — does not lock main overlay; editing locked via `comparisonPending` in outlet context
- **Baseline selected:** Lock banner; "You selected your baseline resume. Editing is disabled."
- **Q&A in progress:** Amber banner; non-blocking

---

## 9. Data Model Summary

| Entity | Key Fields |
|--------|------------|
| **Application** | `jd_text`, `use_baseline_comparison`, `baseline_comparison_snapshot`, `selected_resume_source`, `latest_hr_score`, `latest_ats_score` |
| **ApplicationVersion** | summary, selected_bullets, competencies, ats_score, hr_report (FK) |
| **UserProfile** | `baseline_extracted_text`, `baseline_original_filename`, `baseline_file_path` |
| **ExtractedJDRequirements** | explicit_requirements, implicit_requirements, key_skills, `source_jd_hash` (from extraction LLM or standalone extract) |

---

## 10. LLM vs Non-LLM

| Operation | LLM | Non-LLM |
|-----------|-----|---------|
| Generation | ✅ 1–2 (see §4.2) | — |
| Feedback events | — | Optional `POST /api/feedback/events` (persisted events, no LLM) |
| Baseline comparison | ❌ | ATS (spaCy), resume stats, JD heuristic |
| HR review | ✅ 1 (manual) | — |
| Checker | ✅ 1 | NLI (local) |
| ATS score | ❌ | spaCy + TF-IDF |
| Consistency check | ✅ 1 | — |
| Improve bullet | ✅ 1 | — |
| Q&A | ✅ | — |
| Export | ❌ | — |

---

## 11. Edge Cases & UX Considerations

1. **No baseline file + toggle on:** JDInput shows "Upload your current resume in Settings → Profile to enable comparison." Comparison auto-trigger will 400; user sees error toast.
2. **Legacy snapshot:** Old `baseline_comparison_snapshot` (from previous HR-based flow) may lack `resume_analysis` / `jd_requirements`. Banner validates shape and returns null if incomplete — user must regenerate or re-run comparison.
3. **Regeneration:** Clears snapshot and selected_resume_source; comparison re-triggers for new version.
4. **Baseline re-upload (Settings):** `clear_baseline_caches_for_profile` clears snapshot, selected_resume_source, baseline_hr_report on all applications for that profile.
5. **Version switch:** User can switch versions in dropdown; comparison snapshot is per-application (not version-keyed) — shows comparison for last run, which was for current/latest version in typical flow.

---

## 12. API Endpoints (Relevant to Flow)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/applications/:id/generate` | JD + company profile → recommendations (1–2 LLMs; see §4.2) |
| POST | `/api/applications/:id/extract` | Standalone JD extraction (same as generate cold-path step) |
| POST | `/api/feedback/events` | Optional client analytics events (no LLM) |
| POST | `/api/applications/:id/versions/:vid/baseline-comparison` | ATS + JD coverage (no HR) |
| POST | `/api/applications/:id/versions/:vid/review` | HR review on tailored version |
| POST | `/api/applications/:id/versions/:vid/review-baseline` | HR review on baseline text |
| GET | `/api/applications/:id/versions/:vid/ats-score` | ATS keyword score |
| PUT | `/api/applications/:id` | Update app (e.g. `selected_resume_source`) |
| POST/DELETE | `/api/profile/baseline` | Upload/remove global baseline resume |

---

## 13. Suggested Review Focus

- **Flow clarity:** Is the split between automatic (ATS) vs manual (HR) clear to users?
- **Copy:** JDInput, BaselineComparisonBanner, HR fit tab — consistent terminology?
- **Detailed comparison:** Are resume stats, JD requirement lists, keyword sections sufficient or overwhelming?
- **Error handling:** 400 on comparison without baseline — is messaging adequate?
- **Lock UX:** Baseline selection locks editing — is "Switch to tailored" discoverable?
- **Q&A gating:** Requires HR first — is that constraint explained?
