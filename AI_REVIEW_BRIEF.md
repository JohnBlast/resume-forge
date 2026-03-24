# ResumeForge — AI Review Brief

**Purpose:** Provide another AI with sufficient context to review the product for improvements — prompt quality, output design, pipeline logic, and effectiveness.  
**Use with:** `BUSINESS_CASE_OVERVIEW.md` (problem, positioning) + this document (how it works, prompts, outputs).  
**Last updated:** March 2026 (generation: extract + phase-2 tailoring; see §2)

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [End-to-End Pipeline](#2-end-to-end-pipeline)
3. [Prompt Specifications](#3-prompt-specifications)
4. [Output Schemas](#4-output-schemas)
5. [Non-LLM Components](#5-non-llm-components)
6. [Key Files & Entry Points](#6-key-files--entry-points)
7. [Areas for Improvement Focus](#7-areas-for-improvement-focus)

---

## 1. System Architecture

```
User → [Dashboard / Application Workspace] → Backend API → Services
                                                              ├── Generation (LLM)
                                                              ├── Checker (LLM + NLI)
                                                              ├── HR Reviewer (LLM)
                                                              ├── ATS Scorer (spaCy + TF-IDF)
                                                              └── Relevance Scorer (algorithmic)
```

**Data flow:**
- **Bullet Bank** and **Skills Bank** = immutable source of truth. Never modified by AI.
- **Application** = workspace per job. Contains JD, versions, extracted requirements.
- **ApplicationVersion** = snapshot of resume state. Created on every generate or save.
- **SelectedBullet** = bullet chosen from bank for a version; may be rewritten. Links to `source_bullet_id`.
- **RelevanceRanking** = per-bullet JD relevance score (0–100). Computed post-generation for full bank.

---

## 2. End-to-End Pipeline

### Stage 1: Generation

**Trigger:** User clicks Generate after pasting JD.  
**Endpoint:** `POST /api/applications/{id}/generate`  
**Prompts (runtime):** `prompts/generation_extract_v1.txt` (extraction only) → `prompts/generation_phase2_v1.txt` (tailoring only). The file `generation_v1.txt` is a legacy **single-call** combined template kept for reference/tests; the main app path does not use it.

**Flow:**
1. **JD hash:** If persisted `ExtractedJDRequirements.source_jd_hash` matches the current JD, skip extraction (**warm path — one tailoring LLM call**). Otherwise run extraction first (**cold path — two sequential LLM calls**).
2. **Extraction (cold path):** `extract_and_persist_jd_requirements` loads `generation_extract_v1.txt`, injects `{jd_text}`, parses JSON, normalizes, replaces the app’s `ExtractedJDRequirements` row, sets `source_jd_hash`.
3. **Tailoring:** Load `generation_phase2_v1.txt`; inject `{pre_extracted_json}` (structured requirements from DB — phase 2 does **not** embed raw JD text). Also inject profile, banks, examples, `company_profile`, `baseline_resume`, `generation_mode`, etc.
4. Parse tailoring JSON; validate `source_bullet_id` against bank.
5. **Response merge:** `extracted_jd_requirements` in the API response is always taken from the **database** row, not from re-parsing model output.
6. **Post-processing:** Relevance scorer computes 0–100 for *all* bank bullets (algorithmic, not LLM); ATS scorer scores keyword match.
7. Persist: `ApplicationVersion`, `SelectedBullet`, `RelevanceRanking` (extraction row already persisted on cold path or reused on warm path).

**Optional:** `POST /api/applications/{id}/extract` runs the same extraction step alone (for explicit “Extract requirements” in the UI).

**Output:** See [§4.1 GenerateResponse](#41-generateresponse).

**Analytics:** The UI may fire `POST /api/feedback/events` (fire-and-forget) for events such as `generation_completed`, `checker_flag_dismissed`, `bullet_removed`, `bullet_added_from_bank` — local decision-layer signals, not user-facing errors.

---

### Stage 2: User Curation

User may swap bullets, override competencies, change display modes. ATS score updates in real time (NLP only). No LLM.

---

### Stage 3: Hallucination Check

**Trigger:** User clicks Check.  
**Endpoint:** `POST /api/applications/{id}/versions/{vid}/check`  
**Prompts:** `prompts/checker_v1.txt` (LLM) + NLI model (local)

**Flow:**
1. **LLM Checker:** For each `SelectedBullet`, compare `rewritten_text` (candidate) vs `original_text` (verified source). Rules: metrics verbatim (CHK-1–3), claims traceable (CHK-4–5), entities exact (CHK-6–7), category preservation (CHK-8), summary/competency checks (CHK-9–11). Formatting: CHK-13 ignores HTML `<strong>` and markdown `**` as non-content.
2. **NLI Scorer:** Runs in parallel. `cross-encoder/nli-deberta-v3-base` scores entailment for each (source, output) pair. Returns 0.0–1.0 per bullet.
3. **Combined matrix:** Apply `combined_flags.py` logic:
   - PASS + NLI ≥ 0.7 → Green, no flag
   - PASS + NLI 0.5–0.7 → Yellow, "Low confidence — review recommended"
   - PASS + NLI < 0.5 → Red, "Likely drift — action required"
   - FAIL (any NLI) → Red, show LLM flag reason

**Output:** See [§4.2 CheckerResponse](#42-checkerresponse).

---

### Stage 4: HR Reviewer

**Trigger:** User clicks HR Review.  
**Endpoint:** `POST /api/applications/{id}/versions/{vid}/review`  
**Prompt:** `prompts/hr_reviewer_v1.txt`

**Flow:**
1. Load extracted JD requirements, resume content (summary + bullets + competencies), unused bullets (relevance_rankings where `selected_by_ai=false`, score ≥ 10).
2. LLM call (Claude Opus, temp 0.2) evaluates: keyword match, seniority signals, requirement coverage, gaps, recommendations, overall score 0–100.
3. Parse JSON; persist `HRReport`.

**Output:** See [§4.3 HR Report](#43-hr-report).

---

### Stage 5: Export

**Options:** Copy from UI; optional Google Docs export (OAuth). No DOCX/PDF in-app template export.

---

## 3. Prompt Specifications

### 3.1 Generation (extract + phase 2)

**Models:** Same task config as before (`generation` in model config). **Tailoring temp:** 0.3; **extraction** uses a capped low temperature in code. **Structure:** XML-tagged sections in each template.

| File | Role |
|------|------|
| `generation_extract_v1.txt` | JD-only extraction → JSON requirements; `{jd_text}`. Persisted as `ExtractedJDRequirements`. |
| `generation_phase2_v1.txt` | Tailoring: select/rewrite bullets, summary, competencies, display modes. Injects `{pre_extracted_json}` from DB (no raw JD block). |
| `generation_v1.txt` (legacy) | Single template that combined extraction + tailoring in **one** LLM call; **not** used by `generate()` anymore. |

Phase 2 content mirrors the consolidated spec’s tailoring rules: `<role>`, `<rules>`, `<quality_standard>`, banks, examples, `<task>` for bullet selection and rewrite — see `prompt-specs-consolidated.md` §1 for rule IDs (AH, QS), noting the consolidated diagram may still show `<job_description>` while runtime phase 2 uses structured `pre_extracted_json` instead.

**Injectables (phase 2):** `{pre_extracted_json}`, `{user_profile_content}`, `{static_prompt}`, `{skills_bank_content}`, `{bullet_bank_content}`, `{resume_structure_content}`, `{application_instructions_tag}`, `{company_profile_block}`, `{baseline_resume_block}`, `{preserve_threshold_rule}`, `{generation_mode}`, etc. (see template).

**Full spec:** `prompt-specs-consolidated.md` §1; runtime prompts under `backend/app/prompts/` are authoritative.

---

### 3.2 Hallucination Checker (`checker_v1.txt`)

**Model:** Claude Sonnet (default). **Temp:** 0.0 (deterministic).

| Section | Content |
|---------|---------|
| `<role>` | Factual accuracy auditor. Err toward flagging. False positive = 5s to dismiss; false negative = credibility loss. |
| `<rules>` | CHK-1–CHK-13: metrics verbatim, no combined/rounded, claims traceable, scope preserved, entities exact, category preservation, summary/competency checks. CHK-13: strip `**`/`<strong>` before comparison. |
| `<output_format>` | JSON only (no reasoning block in current runtime). `bullet_results`, `summary_results`, `competency_results` with status, severity (low|medium|high), flag_reason, rule_violated. |
| `<audit_pairs>` | For each bullet: `<verified_source>`, `<candidate_text>`. |

**Note:** Consolidated spec describes two-phase (reasoning + verdict); runtime checker returns JSON only. Severity calibration examples in prompt.

---

### 3.3 HR Reviewer (`hr_reviewer_v1.txt`)

**Model:** Claude Opus. **Temp:** 0.2.

| Section | Content |
|---------|---------|
| `<role>` | Skeptical HR reviewer. Not helpful, not encouraging. Last honest checkpoint. |
| `<evaluation_criteria>` | EC-1–EC-13: keyword match, seniority, requirement coverage, gap analysis with bank bullets, coherence, condensed role handling, recency, years-of-experience, quantification density, summary hook, dealbreaker detection, positioning recommendations, transferable value. |
| `<scoring_rubric>` | 0–100 by category. Weights: keyword 25%, seniority 20%, requirement coverage 25%, coherence 10%, resume effectiveness 20%. |
| `<tone>` | Direct, critical, specific. No encouragement, no softening. |
| `<output_format>` | JSON: overall_score, category_scores, gaps (with matching_bank_bullet), recommendations, overall_recommendation, recommendation_rationale, regeneration_candidates. Rules: cite bullets by text, never by ID alone. |
| `<unused_bullets>` | Top 50 by relevance where selected_by_ai=false, score ≥ 10. |

---

## 4. Output Schemas

### 4.1 GenerateResponse

```json
{
  "version_id": "str",
  "version_number": 1,
  "extracted_jd_requirements": {
    "explicit_requirements": ["str"],
    "implicit_requirements": ["str"],
    "key_skills": ["str"],
    "seniority_signals": ["str"],
    "valued_adjacent_capabilities": ["str"]
  },
  "summary": "str",
  "selected_bullets": [
    {
      "selected_bullet_id": "str",
      "source_bullet_id": "str",
      "role_company": "str",
      "role_title": "str",
      "original_text": "str",
      "rewritten_text": "str",
      "relevance_score": 0-100,
      "display_mode": "expanded|condensed",
      "matched_jd_requirements": ["str"],
      "preserved": false
    }
  ],
  "competencies": [{"category": "str", "skills": ["str"], "omitted": false}],
  "role_display_modes": {"Company": "expanded|condensed"},
  "condensed_lines": {"Company": "str"},
  "relevance_rankings": [{"bullet_id": "str", "relevance_score": 0-100, "selected_by_ai": false}],
  "ats_score": {"score": 0-100, "matched_keywords": [], "missing_keywords": []}
}
```

---

### 4.2 CheckerResponse

```json
{
  "llm_results": [
    {
      "selected_bullet_id": "str",
      "status": "pass|fail",
      "flag_reason": "str",
      "rule_violated": "CHK-N"
    }
  ],
  "nli_results": [
    {
      "selected_bullet_id": "str",
      "entailment_score": 0.0-1.0,
      "confidence_level": "high|low_confidence|likely_drift"
    }
  ],
  "combined_flags": [
    {
      "selected_bullet_id": "str",
      "llm_status": "pass|fail",
      "nli_score": 0.0,
      "severity": "high|medium|low",
      "action_required": true,
      "flag_reason": "str"
    }
  ],
  "summary_results": [{"claim": "str", "status": "pass|fail", ...}],
  "competency_results": [{"skill": "str", "status": "pass|fail", ...}],
  "overall_pass": false
}
```

---

### 4.3 HR Report

```json
{
  "overall_score": 0-100,
  "category_scores": {
    "keyword_match": 0-100,
    "seniority_signals": 0-100,
    "requirement_coverage": 0-100,
    "overall_coherence": 0-100,
    "resume_effectiveness": 0-100
  },
  "gaps": [
    {
      "jd_requirement": "str",
      "requirement_type": "explicit|implicit",
      "resume_status": "fully_addressed|partially_addressed|not_addressed",
      "dealbreaker": false,
      "detail": "str",
      "matching_bank_bullet": {"bullet_id": "str", "bullet_text": "str", "relevance_score": 0-100} | null
    }
  ],
  "recommendations": [
    {
      "priority": 1,
      "action": "str",
      "reason": "str",
      "target_section": "str",
      "impact": "high|medium|low"
    }
  ],
  "overall_recommendation": "apply_as_is|apply_with_revisions|significant_gaps",
  "recommendation_rationale": "str",
  "regeneration_candidates": [{"bullet_id": "str", "bullet_text": "str", "closes_gap": "str", "impact": "high|medium"}]
}
```

---

### 4.4 ATS Score (non-LLM)

```json
{
  "score": 0-100,
  "matched_keywords": ["str"],
  "missing_keywords": ["str"],
  "keyword_locations": {"keyword": ["summary", "Company bullet 1", "competencies"]}
}
```

---

## 5. Non-LLM Components

### 5.1 ATS Scorer (`scoring/ats_scorer.py`)

- **Method:** spaCy `en_core_web_sm` for NER + noun chunks; TF-IDF on resume content.
- **Keywords:** Extracted from JD; stop words filtered. Skills, tech, entities prioritized.
- **Score:** 0–100 based on keyword presence in summary, bullets, competencies.
- **No LLM.** Updates in &lt;500ms during curation.

---

### 5.2 NLI Scorer (`verification/nli_scorer.py`)

- **Model:** `cross-encoder/nli-deberta-v3-base` (local, ~500MB).
- **Input:** List of (source_text, output_text) pairs.
- **Output:** Entailment score 0.0–1.0 per pair. Higher = output consistent with source.
- **3-way NLI:** Contradiction, neutral, entailment. Softmax → entailment class.

---

### 5.3 Relevance Scorer (`scoring/relevance_scorer.py`)

- **Method:** Algorithmic (no LLM). Uses extracted JD requirements, TF-IDF, recency, seniority alignment.
- **Scope:** Computed for *all* bank bullets post-generation. LLM only assigns relevance to *selected* bullets; system fills full ranking for curation UI.

---

## 6. Key Files & Entry Points

| Purpose | Path |
|---------|------|
| Generation service | `backend/app/services/generation_service.py` |
| JD extraction (shared with generate cold path) | `backend/app/services/jd_extraction_service.py` |
| Checker service | `backend/app/services/checker_service.py` |
| HR reviewer service | `backend/app/services/hr_reviewer_service.py` |
| Extraction prompt | `backend/app/prompts/generation_extract_v1.txt` |
| Tailoring prompt | `backend/app/prompts/generation_phase2_v1.txt` |
| Legacy combined prompt (reference/tests) | `backend/app/prompts/generation_v1.txt` |
| Feedback events API | `backend/app/routes/feedback.py` |
| Checker prompt | `backend/app/prompts/checker_v1.txt` |
| HR reviewer prompt | `backend/app/prompts/hr_reviewer_v1.txt` |
| NLI scorer | `backend/app/verification/nli_scorer.py` |
| Combined flags matrix | `backend/app/verification/combined_flags.py` |
| ATS scorer | `backend/app/scoring/ats_scorer.py` |
| Relevance scorer | `backend/app/scoring/relevance_scorer.py` |
| Consolidated prompt spec | `prompt-specs-consolidated.md` |
| Business overview | `BUSINESS_CASE_OVERVIEW.md` |
| PRD | `prd.md` |
| Constitution | `constitution.md` |

---

## 7. Areas for Improvement Focus

When reviewing, consider:

### Prompts

- **Clarity:** Are rules (AH, CHK, QS, EC) unambiguous? Any conflicts?
- **Ordering:** Large content (bank, JD) before task — optimal for long-context?
- **Injection safety:** XML escaping, length limits, malformed input handling.
- **Few-shot:** Do default examples bias toward PM roles? Generalizability.
- **Output format:** JSON structure vs. model tendency to add prose. Robustness of parsing.

### Output Design

- **Checker:** Severity (low/medium/high) — are thresholds sensible? Combined matrix: any edge cases?
- **HR gaps:** `matching_bank_bullet` — is it actionable? Cite-by-text rule enforced?
- **Relevance:** Algorithmic vs. LLM-assigned scores — consistency, user trust.

### Pipeline

- **Generation:** Cold path = extraction LLM then tailoring LLM; warm path = tailoring LLM only (JD hash hit). Requirements in responses come from DB.
- **Generation → Checker:** Does checker receive user-edited text or only AI output? (Checker runs on current version, which may include user edits.)
- **Relevance:** LLM scores selected bullets; system computes full bank. Any redundancy or conflict?
- **Error handling:** Malformed JSON, missing fields, source_bullet_id not in bank.

### Effectiveness

- **Accuracy targets:** ≥95% fabricated-metric detection, ≥90% NLI drift flagging. Are these testable? Achieved?
- **User flow:** 15 min JD-to-export. Where are friction points?
- **Gaps vs. PRD:** HR quick-swap, AI cut suggestions, re-check single bullet — impact on effectiveness.

### Spec vs. Runtime

- `prompt-specs-consolidated.md` may lag `prompts/*.txt`. Generation is implemented as **extract** + **phase2** files, while the consolidated §1 diagram may still describe a single template with `<job_description>` — phase 2 uses `{pre_extracted_json}` instead.
- Checker spec mentions reasoning block; runtime returns JSON only. Any other drift?
