# ResumeForge — Improvement & Cost Reduction Plan

**Created:** 2026-03-23
**Scope:** LLM cost reduction, prompt improvements, suitability-focused comparison, duplicate bullet fix

---

## Table of Contents

1. [Lower LLM Costs](#1-lower-llm-costs)
2. [Prompt Spec Improvements](#2-prompt-spec-improvements)
3. [Suitability-Focused Comparison](#3-suitability-focused-comparison)
4. [Fix Duplicate Bullets in Editor](#4-fix-duplicate-bullets-in-editor)
5. [Implementation Order](#5-implementation-order)
6. [Verification Checklist](#6-verification-checklist)

---

## 1. Lower LLM Costs

### Current LLM Call Map

| Operation | Calls | Model | Est. Input Tokens | Est. Output Tokens | Notes |
|-----------|-------|-------|-------------------|-------------------|-------|
| Generation (Phase 1+2) | 1 | Sonnet | 5,000–12,000 | 3,000–6,000 | Phase 1 cacheable by JD hash |
| Generation (Phase 2 only) | 1 | Sonnet | 4,000–10,000 | 3,000–6,000 | When JD cached |
| HR Review (tailored) | 1 | Sonnet | 3,000–5,000 | 2,000–4,000 | Manual trigger |
| HR Review (baseline) | 1 | Sonnet | 2,000–4,000 | 1,500–3,000 | Manual trigger |
| Checker | 1 | Sonnet | 2,000–4,000 | 1,000–2,000 | + local NLI in parallel |
| Consistency | 1 | Sonnet | 5,000–12,000 | 3,000–6,000 | Full re-generation at temp 0.5 |
| Q&A Classify | 0–1 | Sonnet | 500–1,000 | 200–500 | Can use heuristic instead |
| Q&A Generate | 1 | Sonnet | 2,000–4,000 | 1,000–3,000 | Per question batch |
| Bullet Improve | 1 | Sonnet | 500–1,000 | 200–500 | Per bullet |
| Baseline Comparison | 0 | — | — | — | Pure ATS/heuristic |
| **Typical full workflow** | **6–9** | | **~25,000–50,000** | **~12,000–25,000** | |

### 1A. Move Relevance Scoring Out of LLM → Algorithmic

**Impact: HIGH — saves ~30% of generation output tokens**

Currently the generation prompt asks the LLM to produce `relevance_rankings` for EVERY bullet in the bank (not just selected ones). For a bank of 50+ bullets, this is a massive output cost, and the LLM is mediocre at precise numerical scoring anyway.

**Change:**
- Remove `relevance_rankings` from the generation prompt output format
- Remove the `<relevance_scoring>` rubric section (lines 72–102 in `generation_v1.txt`, saves ~380 tokens per call)
- Compute relevance scores server-side after generation using a hybrid approach:
  1. **TF-IDF keyword overlap** (40% weight) — reuse `ats_scorer.py` logic on individual bullets vs JD
  2. **Requirement coverage** (30% weight) — check each bullet against `extracted_jd_requirements` using `_requirement_hit()` logic from `baseline_comparison_service.py`
  3. **Seniority alignment** (20% weight) — compare bullet metadata (job_title, date_range) against JD seniority_signals
  4. **Recency** (10% weight) — derived from `date_range_end` on BulletBankEntry

**Files to modify:**
- `backend/app/prompts/generation_v1.txt` — remove `<relevance_scoring>` section; remove `relevance_rankings` from output format
- `backend/app/prompts/generation_phase2_v1.txt` — same removals
- `backend/app/services/generation_service.py` — after LLM response, compute `relevance_rankings` algorithmically for all bank bullets; keep the LLM's implicit ranking (order of selected_bullets) for selected ones
- **New file:** `backend/app/scoring/relevance_scorer.py` — implement `compute_relevance_scores(jd_text: str, extracted_requirements: dict, bullets: list[BulletBankEntry]) -> list[dict]`

**LLM still handles:**
- Which bullets to SELECT (it sees the full bank and picks the best ones)
- The `relevance_score` on each `selected_bullet` (keep this — it's useful for ordering and only applies to 10–20 bullets, not 50+)

**LLM no longer handles:**
- Scoring ALL bank bullets (the `relevance_rankings` array)
- Applying the scoring rubric numerically

**Token savings estimate:** ~1,500–3,000 output tokens per generation call (the `relevance_rankings` array for 50+ bullets).

---

### 1B. Consolidate Generation Prompts (v1 + Phase 2)

**Status (March 2026):** Superseded by **strict separation**: `generation_extract_v1.txt` (extraction) + `generation_phase2_v1.txt` (tailoring) with `jd_extraction_service` + `generation_service._load_phase2_prompt_template()`. Cold path runs both; warm path runs phase 2 only when `source_jd_hash` matches.

The **optional** future work below (single `generation_v2.txt` with conditional blocks) would merge files for maintenance only — not required for correctness.

**Historical note —** `generation_v1.txt` (combined single-call) and `generation_phase2_v1.txt` share ~70% rule content (AH, QS). Differences were: combined includes `{jd_text}`; phase 2 includes `{pre_extracted_json}`.

**If pursuing a single template later:**
- Create `generation_v2.txt` with conditional `{phase_1_block}` / `{task_section}`
- Wire `generation_service` to one loader with conditional injection
- Retire duplicate files after migration

---

### 1C. Compress Prompt Rules (AH, QS Sections)

**Impact: MEDIUM — saves ~200–400 input tokens per generation call**

The AH rules (7 rules, 35 lines) and QS rules (15 rules, 27 lines) are verbose. Each includes an explanation + example. The LLM doesn't need examples for every rule — it already understands resume writing.

**Change — compress without losing meaning:**

**Before (AH-1, 2 lines):**
```
AH-1: Every number, metric, percentage, and figure in your output MUST appear verbatim in the source bullet. Do not round, estimate, combine, or approximate. "~70%" stays as "~70%", not "70%" or "roughly 70%".
```

**After (AH-1, 1 line):**
```
AH-1: Numbers/metrics/percentages MUST appear verbatim from source. No rounding, combining, or approximating.
```

Apply this compression to all AH and QS rules. Keep the rule IDs so they're still referenceable. Remove inline examples — they add tokens but the model doesn't need them for these straightforward rules.

**Estimated savings:** ~200 input tokens for AH section, ~150 for QS section, ~100 for output format verbosity.

**Files to modify:**
- `backend/app/prompts/generation_v2.txt` (or v1 if not consolidating)
- `backend/app/prompts/generation_phase2_v1.txt` (if not consolidating)

---

### 1D. Use Haiku for Q&A Classification

**Impact: LOW — saves ~80% on classification call (small absolute savings)**

Q&A classification (`qa_classify_v1.txt`) categorizes questions as behavioral/fit/skill/gap/logistics/sensitive. This is a simple categorization task that Haiku handles well.

**Change:**
- In `qa_generator_service.py`, use `claude-haiku-4-5-20251001` for the classification call
- Keep Sonnet for the actual Q&A answer generation (quality matters there)
- The config already supports per-operation model overrides via `get_effective_config(db, "qa_classifier")`

**Files to modify:**
- `backend/app/services/qa_generator_service.py` — use `get_effective_config(db, "qa_classifier")` with Haiku default
- `backend/app/config.py` (or equivalent) — add `qa_classifier` config section defaulting to Haiku

---

### 1E. Skip Full Re-generation for Consistency Check

**Impact: MEDIUM — saves 1 full generation call (~8,000–15,000 tokens)**

Currently consistency check re-runs `generate()` at temperature 0.5 and compares bullet-by-bullet. This is the most expensive single operation besides generation itself.

**Change — lightweight consistency check:**
1. Instead of full re-generation, send a focused prompt with ONLY the selected bullets + JD requirements
2. Ask the LLM: "For each bullet, would you select and rewrite it the same way? Flag any bullet where a different bank bullet would be more appropriate or where the rewriting introduced drift."
3. This needs ~2,000 input tokens (selected bullets + requirements) vs ~8,000 (full bank + all rules)

**New prompt:** `consistency_check_v2.txt` (~60 lines)
- Input: selected_bullets (with source text), extracted_jd_requirements, JD text
- Output: list of `{bullet_id, consistent: bool, concern: string}`
- No need for full bank, no need for all rules — just evaluating existing selections

**Files to modify:**
- `backend/app/prompts/consistency_check_v2.txt` — new lightweight prompt
- `backend/app/services/consistency_service.py` — use new prompt instead of calling `generate()`

---

### 1F. Anthropic Prompt Caching (If Available)

**Impact: HIGH — up to 90% reduction on cached prefix tokens**

The static portions of generation prompts (rules, quality standards, output format) are identical across calls and comprise ~40% of input tokens. If using Claude API with prompt caching:

**Change:**
- Structure prompts so static content (rules, format, examples) comes first
- Dynamic content (JD, bullet bank, user profile) comes after the cache breakpoint
- Add `cache_control` markers in the API call

**Files to modify:**
- `backend/app/services/generation_service.py` — restructure prompt construction order
- `backend/app/services/hr_reviewer_service.py` — same restructuring
- Provider abstraction layer — pass cache control hints

**Note:** Only applicable if using Anthropic API directly (not through a proxy that strips caching).

---

### Cost Summary

| Optimization | Token Savings per Typical Workflow | Effort |
|--------------|-----------------------------------|--------|
| 1A. Algorithmic relevance scoring | ~3,000–5,000 output tokens | Medium |
| 1B. Consolidate prompts | ~200 tokens + maintenance | Low |
| 1C. Compress rules | ~400–500 input tokens | Low |
| 1D. Haiku for Q&A classify | ~80% of 1 small call | Low |
| 1E. Lightweight consistency | ~6,000–10,000 tokens (1 full call) | Medium |
| 1F. Prompt caching | Up to 90% on static prefix | Medium |

**Combined estimated savings: 25–40% reduction in total tokens per full workflow.**

---

## 2. Prompt Spec Improvements

### 2A. Generation Prompt — Remove Scoring Responsibility, Sharpen Selection Logic

The generation prompt currently asks the LLM to do two things it's mediocre at:
1. Assign precise numerical scores (0–100) to every bullet
2. Follow complex page budget arithmetic (PB-1 through PB-4)

**Changes:**

**Remove scoring rubric** (covered in 1A above). The LLM should focus on SELECTING the best bullets and REWRITING them well — not producing scores.

**Simplify page budget rules:**

Replace PB-1 through PB-4 (23 lines) with:

```
PAGE BUDGET:
- Select up to {max_total_bullets} expanded bullets total (= page_limit × 12).
- Minimum {min_bullets_per_role} expanded bullets per relevant role (skip for early_career).
- Maximum {max_bullets_per_role} bullets per role.
- When cutting: condense weakest roles first, then drop lowest-match bullets.
- Prefer depth on 2–3 strongest roles over breadth across all roles.
```

This is 5 lines instead of 23, and provides the same constraints.

**Files to modify:**
- `backend/app/prompts/generation_v2.txt` — replace PB section
- `backend/app/services/generation_service.py` — pre-compute `{max_total_bullets}` and inject it

---

### 2B. HR Review Prompt — Merge Redundant Criteria, Strengthen Suitability Signal

The HR reviewer evaluates 13 criteria (EC-1 through EC-13). Some can be merged:

| Current | Merge Into | Rationale |
|---------|-----------|-----------|
| EC-7 (Recency) | EC-3 (Requirement Coverage) | Recency is a dimension of how well a requirement is addressed |
| EC-9 (Quantification Density) | EC-10 (Summary Hook) → rename "Resume Polish" | Both are about resume quality, not JD fit |
| EC-8 (YoE Claims) | EC-2 (Seniority/Scope) | Years of experience IS a seniority signal |
| EC-13 (Positioning Recs) | EC-4 (Gap Analysis) | Positioning IS the recommendation for closing gaps |

**After merging: 9 criteria instead of 13.** Reduces prompt by ~40 lines.

**Add suitability-focused criterion:**

```
EC-NEW: ROLE FIT NARRATIVE
- Beyond checkbox matching, does this resume CONVINCE a hiring manager this person can do the job?
- Does the career progression tell a story that leads naturally to this role?
- Would a hiring manager reading this resume say "yes, I want to talk to this person"?
- This is the holistic "gut check" — flag when the resume technically covers requirements but doesn't tell a compelling story for THIS specific role.
```

**Files to modify:**
- `backend/app/prompts/hr_reviewer_v1.txt` — merge criteria, add EC-NEW, compress
- `backend/app/prompts/hr_reviewer_baseline_v1.txt` — mirror changes (minus bank-specific criteria)

---

### 2C. Checker Prompt — Add Severity Calibration Examples

The checker currently has severity levels defined but no calibration examples. This leads to inconsistent severity assignment.

**Add after the SEVERITY LEVELS section:**

```
CALIBRATION:
- "Source says 'Reduced costs by ~70%', candidate says 'Cut costs by 70%'" → HIGH (dropped tilde = precision change)
- "Source says 'Led 4 engineers', candidate says 'Managed a team of engineers'" → MEDIUM (dropped team size = category loss)
- "Source says 'Built ML pipeline', candidate says 'Developed ML pipeline'" → PASS (synonym, no meaning change)
- "Source says 'Grew revenue $2M', candidate says 'Drove $2M revenue growth'" → PASS (restructured, facts preserved)
```

**Files to modify:**
- `backend/app/prompts/checker_v1.txt` — add calibration examples after severity section

---

### 2D. Generation Prompt — Strengthen Baseline-Aware Rules

The BA rules (BA-1 through BA-6) are injected when `use_baseline_comparison` is on. Currently they focus on "don't regress" and "fix weaknesses." Add:

```
BA-7: SUITABILITY FOCUS — When the baseline addresses a requirement through real project experience (even if poorly worded), and the bank has no equivalent experience, preserve that coverage by selecting the closest bank bullet. Flag in warnings if coverage would drop.

BA-8: NARRATIVE COHERENCE — The tailored resume must tell a story at least as compelling as the baseline's career narrative. If the baseline shows a clear progression (IC → Lead → Manager), the tailored version must preserve or strengthen that thread.
```

**Files to modify:**
- `backend/app/services/generation_service.py` — add BA-7 and BA-8 to the baseline block injection

---

### 2E. Summary-Specific Improvements

The summary section often produces generic output despite AH-5b rules. Strengthen with:

**Replace AH-5b FORBIDDEN section with stricter phrasing:**

```
FORBIDDEN in summary (auto-fail if present):
- ANY phrase from this list: "proven track record", "passionate about", "results-oriented",
  "measurable impact", "driving growth", "thought leader", "innovative solutions",
  "leveraging expertise", "deep understanding", "strong background"
- Opening with years of experience ("8+ years of...") — lead with a specific achievement instead
- More than 1 generic domain term without a concrete anchor in the same sentence
```

**Files to modify:**
- `backend/app/prompts/generation_v2.txt` — update AH-5b section

---

## 3. Suitability-Focused Comparison

### Current Problem

The baseline comparison (`baseline_comparison_service.py`) uses ONLY:
- ATS keyword matching (spaCy + TF-IDF)
- Token overlap on JD requirements
- Resume stats (word/char/line counts)

This is mechanical, not suitability-focused. A resume could score higher on ATS by keyword-stuffing while being less convincing to a hiring manager. The verdict is based on ATS score diffs and keyword counts — not on whether the resume actually presents the candidate as a good fit.

### Solution: Single-Call Suitability Comparison

Add ONE LLM call that evaluates both resumes side-by-side for suitability. This is cheaper than running two separate HR reviews (which was the previous plan) and produces a more focused comparison.

**New prompt:** `backend/app/prompts/comparison_suitability_v1.txt`

```xml
<role>
You are a hiring manager comparing two versions of the same candidate's resume against a specific job description. Your job is to determine which version makes a stronger case for this candidate.

You are NOT comparing two different candidates. Both resumes describe the SAME person — one is their existing resume (baseline), the other is a tailored version. You are deciding which presentation is more effective for this specific role.
</role>

<evaluation>
Compare both resumes on these dimensions:

1. REQUIREMENT COVERAGE: Which version addresses more JD requirements? Which has gaps the other fills?
2. SENIORITY FIT: Which reads at the right level for this role? Does either over-position or under-position?
3. NARRATIVE STRENGTH: Which tells a more compelling story for THIS specific role? Career progression, role relevance, coherent thread?
4. EVIDENCE QUALITY: Which provides stronger, more specific, more recent evidence for key requirements?
5. OVERALL IMPRESSION: If you had 30 seconds with each resume, which would make you want to schedule an interview?

Do NOT focus on keyword counts or ATS scores — focus on whether a human hiring manager would prefer one over the other.
</evaluation>

<output_format>
Return ONLY valid JSON:

{
  "verdict": "use_tailored|use_baseline|close_call",
  "overall_summary": "2-3 sentences explaining which is stronger and why",
  "tailored_score": 0-100,
  "baseline_score": 0-100,
  "dimension_comparison": [
    {
      "dimension": "requirement_coverage|seniority_fit|narrative_strength|evidence_quality|overall_impression",
      "winner": "tailored|baseline|tie",
      "explanation": "1-2 sentences"
    }
  ],
  "tailored_strengths": ["Specific advantage 1", "..."],
  "baseline_strengths": ["Specific advantage 1", "..."],
  "critical_differences": ["The most important difference that should drive the decision"]
}

RULES:
- Score each resume 0-100 as a hiring manager would (not ATS)
- verdict = "use_tailored" if tailored_score > baseline_score by 5+
- verdict = "use_baseline" if baseline_score > tailored_score by 5+
- verdict = "close_call" if within 5 points
- Be specific in explanations — cite actual resume content
</output_format>

<job_description>
{jd_text}
</job_description>

<jd_requirements>
{extracted_requirements}
</jd_requirements>

<baseline_resume>
{baseline_text}
</baseline_resume>

<tailored_resume>
{tailored_text}
</tailored_resume>

<task>
Compare both resumes as a hiring manager would. Focus on suitability — which version makes this candidate look like a stronger fit for THIS specific role? Be direct and specific.

Return the JSON output. No prose before or after.
</task>
```

**Cost:** ~2,000–4,000 input tokens (both resumes + JD + requirements), ~500–1,000 output tokens. ONE call vs TWO HR reviews.

### Implementation

**Modify:** `backend/app/services/baseline_comparison_service.py`

```python
async def run_baseline_comparison(db, application_id, version_id) -> dict:
    # ... existing ATS scoring (keep — it's cheap and useful) ...

    # NEW: Add suitability comparison (single LLM call)
    suitability = await _run_suitability_comparison(
        db, jd_text, extracted_requirements, baseline_text, tailored_text
    )

    # Combine ATS + suitability for final verdict
    result = {
        "mode": "ats_and_suitability",
        "baseline": {
            "ats_result": _ats_to_dict(baseline_ats),
            "resume_analysis": _resume_stats(baseline_text),
        },
        "tailored": {
            "ats_result": _ats_to_dict(tailored_ats),
            "resume_analysis": _resume_stats(tailored_text),
        },
        "delta": {
            "ats_score_diff": round(ats_score_diff, 1),
            "new_keywords_matched": new_keywords,
            "lost_keywords": lost_keywords,
            "shared_keywords": shared_keywords,
            "jd_requirements": jd_cov,
        },
        "suitability": suitability,  # NEW
        "verdict": suitability["verdict"],  # Use suitability verdict, not ATS
    }

    app.baseline_comparison_snapshot = result
    return result
```

**Key design decisions:**
- The SUITABILITY verdict drives the recommendation (not ATS)
- ATS data is still computed and shown (it's free — no LLM) but as supplementary info
- The comparison prompt sees both resumes in ONE call (cheaper than 2 separate HR reviews)
- The prompt is focused on hiring-manager perspective, not keyword counting

### Frontend Updates

**Modify:** `frontend/src/components/application/BaselineComparisonBanner.tsx`

Update the banner to lead with suitability instead of ATS:

1. **Verdict section** — show `suitability.overall_summary` as the primary recommendation
2. **Dimension comparison cards** — show the 5 dimension comparisons with winner indicators
3. **Strengths** — show tailored_strengths vs baseline_strengths side by side
4. **ATS section** — move to collapsible "Technical details" section (still visible, not primary)
5. **Critical differences** — highlight in a callout box

**Files to modify:**
- `frontend/src/components/application/BaselineComparisonBanner.tsx` — restructure to lead with suitability
- `frontend/src/types/application.ts` — add `SuitabilityComparison` type:
  ```typescript
  interface SuitabilityComparison {
    verdict: "use_tailored" | "use_baseline" | "close_call";
    overall_summary: string;
    tailored_score: number;
    baseline_score: number;
    dimension_comparison: Array<{
      dimension: string;
      winner: "tailored" | "baseline" | "tie";
      explanation: string;
    }>;
    tailored_strengths: string[];
    baseline_strengths: string[];
    critical_differences: string[];
  }
  ```
- Update `BaselineComparisonSnapshot` type to include `suitability: SuitabilityComparison`

### Cost Impact

| Before (ATS only) | After (ATS + 1 suitability call) |
|---|---|
| 0 LLM calls | 1 LLM call |
| No suitability insight | Full hiring-manager perspective |
| Cost: $0 | Cost: ~$0.01–0.02 per comparison |

This is cheaper than the previous plan's 2 parallel HR reviews (~$0.04–0.06) while producing a more focused comparison.

---

## 4. Fix Duplicate Bullets in Editor

### Problem

When a bullet is tailored and added to the resume, the user can still see what appears to be the same bullet in the interface, causing confusion about whether they have duplicates.

### Root Cause Analysis

The dedup logic in `CoachingEditor.tsx` (lines 257–265) correctly filters `relevance_rankings` to exclude bullets whose `source_bullet_id` is already in the selected set. So the "More from your bank" section should not show already-selected bullets.

The confusion comes from **two sources:**

**Source A — Visual confusion in the selected bullets section:**
Each selected bullet shows `rewritten_text` (tailored) by default but has a toggle to view `original_text` (bank version). When the tailoring is minor (conservative mode, or the bullet was preserved), the tailored and original look nearly identical. The user sees what appears to be the same text in both views and thinks there are two bullets.

**Source B — Multiple bank bullets with similar text from the same role:**
If the user's bank has two similar bullets from the same company (e.g., one about "led API development" and another about "built REST API infrastructure"), the LLM might select one and the other stays in "More from your bank" — looking like a duplicate to the user even though they're technically different bullets.

### Solution

**4A. Visual clarity for selected bullets — show tailoring delta**

When a bullet's `rewritten_text` is very similar to its `original_text` (or identical), show a clear indicator:

**In the selected bullet card** (`CoachingEditor.tsx`, around line 696):

```tsx
// After the relevance badge, add a tailoring status indicator
{isPreserved ? (
  <span className="...">Preserved (no changes)</span>
) : !changed ? (
  <span className="...">Bank text (formatting only)</span>
) : (
  <span className="...">Tailored</span>
)}
```

This already partially exists (the "Preserved" badge at line 735), but needs to cover the "not changed" case more visibly.

**Remove the "Original" view toggle when text is identical** — if `original_text === rewritten_text` (after stripping bold), don't show the Original/Tailored/Diff toggle at all. There's nothing to compare.

**Files to modify:**
- `frontend/src/components/application/CoachingEditor.tsx`:
  - Around line 696–704: Hide view mode toggle when `!changed && !formattingOnly`
  - Around line 735: Add "Unchanged" badge for non-preserved bullets that weren't modified

---

**4B. Similarity grouping in "More from your bank"**

When the "More from your bank" section shows bullets similar to already-selected ones, visually de-emphasize them and show why they're related.

**Add similarity detection:**

```typescript
// In the useMemo that builds `available` (line 248):
const availableWithSimilarity = availableList.map((rr) => {
  const bankText = rr.bullet?.bullet_text?.toLowerCase() ?? "";
  const isSimilarToSelected = version.selected_bullets.some((sb) => {
    const selectedText = (sb.original_text || "").toLowerCase();
    // Simple Jaccard similarity on word sets
    const wordsA = new Set(selectedText.split(/\s+/).filter(w => w.length > 3));
    const wordsB = new Set(bankText.split(/\s+/).filter(w => w.length > 3));
    const intersection = [...wordsA].filter(w => wordsB.has(w)).length;
    const union = new Set([...wordsA, ...wordsB]).size;
    return union > 0 && intersection / union > 0.5; // 50% word overlap
  });
  return { ...rr, isSimilarToSelected };
});
```

**In the rendering** (around line 1271):
- Show similar bullets with reduced opacity and a "Similar to selected" badge
- Move them to the end of the list (after dissimilar bullets)
- Or: add a toggle "Hide similar to selected" (default: on)

**Files to modify:**
- `frontend/src/components/application/CoachingEditor.tsx`:
  - Lines 248–295: Add similarity detection to the `available` memo
  - Lines 1271–1300: Add visual treatment for similar bullets
  - Add a filter toggle above the "More from your bank" section

---

**4C. Backend — prevent near-duplicate selection**

During generation, the LLM sometimes selects two bank bullets from different roles that cover the same achievement. Add a post-processing dedup step.

**In `generation_service.py`, after parsing LLM response:**

```python
def _dedup_selected_bullets(selected: list[dict], threshold: float = 0.6) -> list[dict]:
    """Remove bullets with >60% text overlap, keeping the higher-scored one."""
    seen_texts = []
    result = []
    for bullet in sorted(selected, key=lambda b: b.get("relevance_score", 0), reverse=True):
        text = _normalize(bullet.get("rewritten_text", ""))
        is_dup = any(_jaccard(text, seen) > threshold for seen in seen_texts)
        if not is_dup:
            result.append(bullet)
            seen_texts.append(text)
        else:
            log.info("Dedup: dropped near-duplicate bullet %s", bullet.get("source_bullet_id"))
    return result
```

**Files to modify:**
- `backend/app/services/generation_service.py` — add `_dedup_selected_bullets()` and call it after parsing LLM response (around line 430)

---

## 5. Implementation Order

Execute in this order to minimize conflicts and maximize incremental value:

### Phase 1 — Quick Wins (Low Risk, Immediate Value)

| # | Task | Files | Est. Effort |
|---|------|-------|-------------|
| 1 | **4A**: Hide Original toggle when text unchanged | `CoachingEditor.tsx` | 30 min |
| 2 | **4C**: Backend dedup for near-duplicate bullets | `generation_service.py` | 45 min |
| 3 | **2C**: Add checker calibration examples | `checker_v1.txt` | 15 min |
| 4 | **1D**: Use Haiku for Q&A classification | `qa_generator_service.py`, config | 30 min |
| 5 | **1C**: Compress AH/QS rules | `generation_v1.txt`, `generation_phase2_v1.txt` | 45 min |

### Phase 2 — Core Improvements (Medium Risk)

| # | Task | Files | Est. Effort |
|---|------|-------|-------------|
| 6 | **1A**: Algorithmic relevance scoring | New `relevance_scorer.py`, `generation_service.py`, both prompt files | 2–3 hours |
| 7 | **4B**: Similarity grouping in bank display | `CoachingEditor.tsx` | 1 hour |
| 8 | **2A**: Simplify page budget rules in prompt | Prompt files | 30 min |
| 9 | **2D**: Add BA-7, BA-8 baseline rules | `generation_service.py` | 30 min |
| 10 | **2E**: Strengthen summary anti-fluff rules | Prompt files | 20 min |

### Phase 3 — Major Changes (Higher Risk, Higher Reward)

| # | Task | Files | Est. Effort |
|---|------|-------|-------------|
| 11 | **3**: Suitability comparison (new prompt + service changes) | New prompt, `baseline_comparison_service.py`, `BaselineComparisonBanner.tsx`, types | 3–4 hours |
| 12 | **2B**: Merge HR review criteria | `hr_reviewer_v1.txt`, `hr_reviewer_baseline_v1.txt` | 1 hour |
| 13 | **1B**: Consolidate generation prompts | New `generation_v2.txt`, `generation_service.py` | 1–2 hours |
| 14 | **1E**: Lightweight consistency check | New prompt, `consistency_service.py` | 2 hours |
| 15 | **1F**: Prompt caching | `generation_service.py`, `hr_reviewer_service.py`, provider layer | 2 hours |

---

## 6. Verification Checklist

### After Phase 1
- [ ] Bullets with identical original/rewritten text don't show the Original/Tailored toggle
- [ ] Generated resume has no near-duplicate bullets across roles
- [ ] Checker severity levels are consistent with calibration examples
- [ ] Q&A classification still works correctly with Haiku
- [ ] Compressed rules don't change generation quality (run 3 test generations, compare)

### After Phase 2
- [ ] Relevance scores in "More from your bank" are reasonable (top bullets match JD)
- [ ] Similar-to-selected bullets are visually de-emphasized or hidden
- [ ] Page budget constraints still hold (check 1-page and 2-page limits)
- [ ] Baseline-aware generation with BA-7/BA-8 doesn't drop existing coverage
- [ ] Summaries don't contain forbidden phrases

### After Phase 3
- [ ] Baseline comparison shows suitability verdict with dimension breakdown
- [ ] ATS data still visible in collapsible section
- [ ] Comparison banner works when `use_baseline_comparison` is on
- [ ] HR review prompt with merged criteria produces comparable scores (test 3 reviews)
- [ ] Consolidated generation prompt produces identical output to separate v1 files
- [ ] Lightweight consistency check detects the same divergences as full re-generation
- [ ] Prompt caching reduces API costs (check billing dashboard)

### Regression Tests
- [ ] End-to-end: Create application → paste JD → generate → verify bullets, summary, competencies
- [ ] HR review on tailored resume produces scored report
- [ ] Checker correctly flags introduced hallucinations
- [ ] Baseline comparison with suitability assessment completes in <60s
- [ ] Q&A generation works with Haiku classifier + Sonnet generator
- [ ] Export to Google Docs includes all selected bullets correctly
