# LLM Cost Reduction Plan — Resume Forge

## Current State

Resume Forge makes **12 distinct LLM call types** in the core loop (when **baseline comparison** is not run), all defaulting to `claude-sonnet-4-20250514`. **Baseline comparison** (profile baseline vs saved tailored version) adds **two HR reviewer** calls per user-triggered run — see `PROJECT_STATUS.md` §5b. Several of the core calls perform tasks that can be replaced or downgraded with minimal quality loss. The system currently spends LLM tokens on classification, light text editing, simple verification, and redundant passes that have cheaper alternatives.

---

## Summary of Savings Opportunities

| #  | Change | Est. Cost Reduction | Risk |
|----|--------|-------------------|------|
| 1  | Replace Q&A classification with heuristics | ~5-8% of total | Low |
| 2  | Replace Q&A polish pass with regex/rules | ~5-8% of total | Low |
| 3  | Downgrade gap verification to Haiku | ~1-2% of total | Low |
| 4  | Downgrade tone extraction to Haiku | ~2-3% of total | Low |
| 5  | Merge tone adaptation into Q&A generation prompt | ~8-12% of total | Medium |
| 6  | Downgrade checker to Haiku (keep NLI as primary) | ~10-15% of total | Medium |
| 7  | Downgrade HR baseline reviewer to Haiku | ~5-8% of total | Low |
| 8  | Cache and reuse JD requirement extraction | ~10-20% of total | Low |
| 9  | Remove bullet sample service LLM call (dev-only) | ~1% of total | None |

**Estimated total reduction: 40-60% of LLM spend**

---

## Detailed Implementation Plan

### Phase 1 — Zero-Risk Removals (no quality impact)

#### 1.1 Replace Q&A Classification with Heuristic Classifier

**Files:** `backend/app/services/qa_generator_service.py`

**Context:** The LLM classification call (`_classify_batch_llm`) categorizes questions into types (behavioral, logistics, sensitive, etc.) and decides whether bullet points are structure guides or independent sub-questions. A heuristic fallback (`infer_question_type_heuristic`) already exists and is used when LLM classification fails. The classification prompt (`prompts/qa_classify_v1.txt`) is essentially pattern-matching on question phrasing.

**Steps:**
1. In `qa_generator_service.py`, find the `_classify_batch_llm` function (~line 372) and the code that calls it
2. Enhance `infer_question_type_heuristic` to also handle the structure-guide vs independent-question splitting logic:
   - If question contains bullet points preceded by "Tell us about", "Describe", "Please provide details" → structure guides
   - If question contains numbered items on unrelated topics → independent sub-questions
   - When in doubt, don't split (matches the existing LLM prompt's own instruction: "When in doubt, DO NOT SPLIT")
3. Add a helper `_classify_batch_heuristic(questions, skill_names)` that returns the same dict format as the LLM version
4. Replace the `_classify_batch_llm` call with `_classify_batch_heuristic` as the default path
5. Optionally keep `_classify_batch_llm` behind a config flag (`qa_use_llm_classifier: bool = False`) for complex edge cases

**Validation:** Run the Q&A generate endpoint with a mix of question types (single questions, multi-bullet structured prompts, numbered independent questions) and compare classification output before/after.

---

#### 1.2 Replace Q&A Polish Pass with Regex Rules

**Files:** `backend/app/services/qa_generator_service.py`, `backend/app/prompts/qa_polish_v1.txt`

**Context:** The `_polish_llm` function (~line 489) makes a full Sonnet call just to strip markdown formatting artifacts and a short list of AI crutch phrases. The prompt (`qa_polish_v1.txt`) explicitly says "Do NOT restructure sentences" — it's purely find-and-replace work. A `strip_ai_phrases` regex function already exists in `tone_service.py` (~line 211).

**Steps:**
1. In `qa_generator_service.py`, create a new function `_polish_regex(text: str) -> str` that:
   - Strips bold markers (`**text**` → `text`), italic markers (`*text*` → `text`)
   - Removes markdown bullet prefixes (`- ` at line start → nothing, or convert to prose)
   - Removes numbered list prefixes (`1. ` → nothing)
   - Strips remnant XML tags and JSON formatting
   - Removes the specific crutch phrases listed in the prompt: "I am confident that", "As an experienced professional", "Leveraging my expertise", "In today's fast-paced environment", "I'd be happy to share", "I'm pleased to describe", "This foundation enabled", "This insight led me to"
   - Removes mechanical transition phrases: "Moving on to...", "In terms of...", "As for...", "With respect to..."
2. Reuse or import `strip_ai_phrases` from `tone_service.py` as the base, extending it with the above patterns
3. Replace the `_polish_llm` call with `_polish_regex`
4. Delete `prompts/qa_polish_v1.txt` or keep for reference

**Validation:** Run Q&A generation on several questions, compare polished output before/after. Check that markdown artifacts are removed and crutch phrases are stripped.

---

#### 1.3 Gate Bullet Sample Service Behind Dev-Only Flag

**Files:** `backend/app/services/bullet_sample_service.py`, `backend/app/config.py`

**Context:** `generate_and_add_sample_bullets` (~line 71) uses Sonnet to generate fake resume bullets. This is a testing/demo utility that should never run in production.

**Steps:**
1. Add a config flag `allow_sample_generation: bool = False` in `config.py`
2. In `bullet_sample_service.py`, check this flag at the top of `generate_and_add_sample_bullets` and raise an error if disabled
3. Set to `True` only in development `.env`

---

### Phase 2 — Model Downgrades (minor quality tradeoff)

#### 2.1 Downgrade Gap Verification to Haiku

**Files:** `backend/app/services/gap_action_service.py`, `backend/app/config.py`

**Context:** The gap verification call (~line 360) checks whether a single bullet addresses a single JD requirement. It returns a simple `{addressed: bool, reason: string}`. This is a straightforward binary classification task — well within Haiku's capabilities.

**Steps:**
1. Add a new config field `gap_verification_model: str = "claude-haiku-4-5-20251001"` in `config.py`
2. In `gap_action_service.py`, use this dedicated model config instead of the reviewer model for the verification call
3. Keep the reviewer model for the actual HR review passes

**Validation:** Test with 10-15 bullet/requirement pairs spanning clear matches, clear misses, and borderline cases. Compare Haiku vs Sonnet verdicts.

---

#### 2.2 Downgrade Tone Extraction to Haiku

**Files:** `backend/app/services/tone_service.py`, `backend/app/config.py`

**Context:** `extract_tone_from_writing_sample` (~line 143) extracts simple metrics (sentence length, vocabulary level, formality score, punctuation style) from a writing sample. It already has a fallback `_parse_tone_json(None, writing_sample)` that computes crude heuristics. Extracting these features is well within Haiku's capability.

**Steps:**
1. Add config field `tone_model: str = "claude-haiku-4-5-20251001"` in `config.py`
2. In `tone_service.py`, use `tone_model` for the extraction call instead of `qa_model`
3. Keep tone adaptation on Sonnet (it needs stronger writing ability) — unless merged per step 2.3

---

#### 2.3 Merge Tone Adaptation into the Q&A Generation Prompt

**Files:** `backend/app/services/qa_generator_service.py`, `backend/app/services/tone_service.py`, `backend/app/prompts/qa_generator_v1.txt`

**Context:** Currently, Q&A answers are generated (Sonnet call #1), then optionally adapted to the user's tone (Sonnet call #2 via `adapt_answer_tone`). This is two sequential Sonnet calls when one could do both. The tone profile JSON and writing sample can be injected directly into the Q&A generation prompt.

**Steps:**
1. In `qa_generator_v1.txt`, add an optional `<tone_profile>` section that includes the tone JSON and writing sample excerpt
2. Add a line to the generation instructions: "Match the answer's voice to the tone profile provided. Mirror sentence length, formality, and vocabulary level."
3. In `_generate_answers_llm`, conditionally include the tone profile in the prompt if one is available
4. In the Q&A generation orchestrator, skip the separate `adapt_answer_tone` call when tone was included in generation
5. Keep `adapt_answer_tone` available as a standalone endpoint for re-toning existing answers

**Validation:** Generate Q&A answers with and without tone profiles. Compare output quality and voice match against the current two-pass approach. Test with distinct writing samples (formal vs casual).

---

#### 2.4 Downgrade Checker LLM to Haiku, Lean on NLI as Primary

**Files:** `backend/app/services/checker_service.py`, `backend/app/config.py`

**Context:** The checker runs two systems in parallel: an LLM fact-check and an NLI entailment scorer (DeBERTa model, local inference). Results are combined via `apply_combined_matrix`. The NLI scorer is already reliable for detecting semantic drift (entailment scores). The LLM pass catches edge cases the NLI misses (e.g., fabricated metrics). Haiku is sufficient for this structured verification task.

**Steps:**
1. Change `checker_model` default in `config.py` from `claude-sonnet-4-20250514` to `claude-haiku-4-5-20251001`
2. No other code changes needed — the existing provider/config system handles this

**Validation:** Run checker on 20+ bullet pairs with known drift/no-drift. Compare Haiku vs Sonnet flag rates. Verify that NLI + Haiku combined matrix produces equivalent outcomes to NLI + Sonnet.

---

#### 2.5 Downgrade HR Baseline Reviewer to Haiku

**Files:** `backend/app/services/hr_reviewer_service.py`, `backend/app/config.py`

**Context:** `run_reviewer_on_text` (~line 347) reviews a raw baseline resume against JD requirements for comparison metrics only. It's not user-facing output — it's used to compute a delta score. The main `run_reviewer` should stay on Sonnet for quality, but the baseline comparison is less sensitive.

**Steps:**
1. Add config field `reviewer_baseline_model: str = "claude-haiku-4-5-20251001"` in `config.py`
2. In `hr_reviewer_service.py`, use `reviewer_baseline_model` in `run_reviewer_on_text` instead of the main reviewer model
3. Keep `run_reviewer` on Sonnet

**Validation:** Compare baseline scores from Haiku vs Sonnet on 5-10 resume/JD pairs. Scores don't need to match exactly — just need to be directionally consistent for the delta comparison.

---

### Phase 3 — Architectural Optimization (largest savings)

#### 3.1 Cache JD Requirement Extraction Across Regenerations

**Files:** `backend/app/services/generation_service.py`, `backend/app/models/` (Application or Version model)

**Context:** Every call to `generate()` sends the full JD + bullet bank + profile to the LLM, which extracts JD requirements and then selects/rewrites bullets. When users regenerate (tweak settings, consistency check, etc.), the JD requirements don't change — only bullet selection does. The JD extraction portion is wasted tokens on regeneration. The consistency check service (`consistency_check_service.py`) calls `generate()` with a different temperature, re-extracting the same JD requirements.

**Steps:**
1. Split the generation prompt into two phases:
   - **Phase A (JD extraction):** Extract `extracted_jd_requirements` from the JD text only. This is deterministic (temp 0.0).
   - **Phase B (Bullet selection/rewrite):** Given the extracted requirements + bullet bank + profile, select and rewrite bullets.
2. Store extracted JD requirements on the `Application` model (new column `jd_requirements_json: Text`)
3. In `generate()`, check if `application.jd_requirements_json` exists and `application.jd_text` hasn't changed since last extraction. If so, skip Phase A.
4. Pass cached requirements into Phase B prompt
5. Update `consistency_check_service.py` to benefit automatically (it calls `generate()`)
6. Add a "re-extract" button/flag for users who want to force re-extraction

**Validation:**
- Verify that cached requirements produce identical bullet selection/rewrite quality
- Measure token savings on regeneration (expect ~30-40% reduction per generate call)
- Test that changing JD text invalidates the cache

---

## Implementation Order

```
Week 1: Phase 1 (1.1, 1.2, 1.3) — pure wins, no quality risk
Week 2: Phase 2 (2.1, 2.2, 2.4, 2.5) — model downgrades, easy config changes
Week 3: Phase 2 (2.3) — prompt merge, needs testing
Week 4: Phase 3 (3.1) — architectural change, needs schema migration
```

## Monitoring

After each phase, compare:
- **Cost:** Track token usage per endpoint via existing structured logging
- **Quality:** Run the checker + HR reviewer on a fixed set of 10 test applications before/after
- **Latency:** Haiku calls should be faster; merged prompts eliminate round-trips

## Config Flags for Rollback

Every change should be gated behind a config flag so it can be reverted per-task without a deploy:
- `qa_use_llm_classifier: bool = False`
- `qa_use_llm_polish: bool = False`
- `gap_verification_model: str`
- `tone_model: str`
- `checker_model: str`
- `reviewer_baseline_model: str`
- `qa_merge_tone_in_generation: bool = True`
- `cache_jd_requirements: bool = True`
