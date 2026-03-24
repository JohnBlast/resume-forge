# End-to-End Test Scenarios — ResumeForge

> **Implementation gaps:** Scenarios E2E-11 (AI cut suggestions), E2E-EC-03 (re-check single bullet), and HR quick-swap from recommendations are not yet implemented. See `PROJECT_STATUS.md` §13 Gaps vs PRD.

### Automated E2E API Tests

Run: `cd backend && python3 -m pytest ../scripts/e2e_test.py -v`  
Or use the full regression gate: `./scripts/regression-gate.sh verify`

Covers: health, config, profile create/update, application CRUD, **reorder**, bullet bank CRUD, **CSV import**, skills bank CRUD, **few-shot full CRUD**, versions (manual save, compare, revert), ATS score, dismiss checker flag, add-bullet-from-gap validation, archive/delete, **model config get/update/reset**, static prompt, Google export, export preview (early careers, strong tags). Uses FastAPI TestClient (no running server). See `scripts/e2e_test.py`. **Baseline resume** (`POST`/`DELETE` `/api/profile/baseline`) and **baseline comparison** (`POST` `.../baseline-comparison`) are covered by `backend/tests/test_baseline_routes.py` in the regression gate’s **backend unit** step, not in `e2e_test.py`. Resetting DB first (`./scripts/clean-db.sh`) ensures a clean state.

---

## 1. Sample Data Reference

**Dataset characteristics:**
- 1 user profile (Senior PM targeting AI/FinTech roles)
- 12 bullet bank entries across 4 companies
- 8 skills across 3 categories
- 1 sample JD for a Senior PM — AI Platform role
- 3 few-shot examples

### User Profile

```json
{
  "full_name": "John Herrera",
  "location": "London, UK",
  "target_titles": ["Senior Product Manager", "Product Lead"],
  "target_industries": ["FinTech", "AI", "Enterprise SaaS"],
  "seniority_level": "Leadership",
  "employment_type": "Full-time",
  "emphasis_skills": ["AI/ML product development", "Platform strategy", "Regulated markets"],
  "exclusions": [],
  "preferred_tone": "Confident & direct",
  "max_bullets_per_role": 5,
  "page_limit": 2
}
```

### Bullet Bank (Subset)

```json
[
  {"bullet_id": "b_001", "company": "Behavox", "job_title": "Product Manager 3 (Senior)", "date_range": "June 2025 – January 2026", "early_career": false, "bullet_text": "Launched Mosaic Scout, an LLM-powered data discovery interface enabling front-office users to generate reports, charts, and tables via natural language. Secured CEO sponsorship and drove migration of 4 of 8 global banking clients to the NextGen platform."},
  {"bullet_id": "b_002", "company": "Behavox", "job_title": "Product Manager 3 (Senior)", "date_range": "June 2025 – January 2026", "early_career": false, "bullet_text": "Architected and deployed Mosaic's AI-ready data model, partnering with Quants, Engineering, and Tier 1-2 banking customers to enable ML pipelines and feature engineering at scale. Integrated Bloomberg and Reuters market data, reducing feature-related client requests by ~70% and enabling downstream AI products including Bond Recommender."},
  {"bullet_id": "b_003", "company": "Behavox", "job_title": "Product Manager 3 (Senior)", "date_range": "June 2025 – January 2026", "early_career": false, "bullet_text": "Built and launched an ML-powered Bond Recommender using transaction and inquiry data, embedding recommendations across platform touchpoints. Increased sales hit rate by 10–15%, helping Tier 1-2 banking customers capture £15M in additional wallet share from their clients."},
  {"bullet_id": "b_004", "company": "Transport Exchange Group", "job_title": "Product Manager", "date_range": "Oct 2022 – June 2025", "early_career": false, "bullet_text": "Pioneered the first KYC/KYB and automated compliance system in the UK's road-based logistics industry, achieving a 99% verification rate among 8,500+ active members."},
  {"bullet_id": "b_005", "company": "Transport Exchange Group", "job_title": "Product Manager", "date_range": "Oct 2022 – June 2025", "early_career": false, "bullet_text": "Led the Data team to release DaaP, generating £1M in revenue within H2 2023 and exceeding the annual revenue target. Collaborated with Sales and Marketing to identify new verticals, contributing £800K in prospective revenue for Q1 2024."},
  {"bullet_id": "b_006", "company": "Transport Exchange Group", "job_title": "Product Manager", "date_range": "Oct 2022 – June 2025", "early_career": false, "bullet_text": "Managed a cross-functional product and data team, fostering an inclusive culture that improved engagement and collaboration. Mentored a Business Analyst and Data Analyst to transition into Product Owner roles, strengthening team capabilities."},
  {"bullet_id": "b_007", "company": "Modulr Finance", "job_title": "Associate Product Manager", "date_range": "Oct 2021 – 2022", "early_career": false, "bullet_text": "Designed and implemented a BACS fund reservation system in collaboration with a credit bureau, enabling financing companies to disburse loans without legal liability. Generated £200K in monthly revenue and facilitated £2M in transaction value."},
  {"bullet_id": "b_008", "company": "TransUnion", "job_title": "Product Manager", "date_range": "Sept 2019 – Dec 2020", "early_career": false, "bullet_text": "Secured approval from four major banks for proof of concepts and pilots, resulting in closed deals."},
  {"bullet_id": "b_009", "company": "RealTair Inc", "job_title": "Product Manager", "date_range": "2017 – 2019", "early_career": true, "bullet_text": "Led Agile transformation across 4 real estate tech products, shipping features in 2-week sprints."},
  {"bullet_id": "b_010", "company": "Omnibus Tech", "job_title": "Co-founder", "date_range": "2016 – 2017", "early_career": true, "bullet_text": "Built and commercialized MVP ERP for legal firms; raised $10K seed, generated $20K revenue."},
  {"bullet_id": "b_011", "company": "Behavox", "job_title": "Product Manager 3 (Senior)", "date_range": "June 2025 – January 2026", "early_career": false, "bullet_text": "Delivered AI-powered self-service ETL with intelligent data mapping and natural language configuration. Reduced data change requests by ~50%, support tickets by ~80%, and time-to-value from weeks to days."},
  {"bullet_id": "b_012", "company": "Behavox", "job_title": "Product Manager 3 (Senior)", "date_range": "June 2025 – January 2026", "early_career": false, "bullet_text": "Led executive workshops and enterprise sales cycles, partnering with Managing Directors and Sales Leads to drive AI platform adoption across regulated banking environments."}
]
```

### Skills Bank

```json
[
  {"category": "Product Leadership & Strategy", "skills": ["Platform strategy", "Roadmapping", "Stakeholder management", "Go-to-market strategy", "Regulated markets"]},
  {"category": "AI/ML & Technical Execution", "skills": ["LLM interfaces", "Recommender systems", "ML pipelines", "NLP", "API design"]},
  {"category": "Toolkit", "skills": ["JIRA", "Figma", "Tableau", "Claude", "Cursor"]}
]
```

### Sample JD

```
Senior Product Manager — AI Platform

We're looking for a Senior Product Manager to lead our AI platform team. You'll define the strategy and roadmap for our ML infrastructure, working closely with engineering and data science to ship products that drive measurable business outcomes.

Requirements:
- 5+ years of product management experience
- Direct experience building AI/ML-powered products
- Track record of shipping products in regulated industries (financial services preferred)
- Experience working with LLMs and NLP technologies
- Stakeholder management across engineering, data science, and business teams
- Experience managing or mentoring product teams
- Strong analytical skills with ability to define and track product metrics

Nice to have:
- Experience with data platforms or ETL systems
- Enterprise sales or customer-facing experience
- Familiarity with BACS, FPS, or UK payments systems
```

---

## 2. Scenarios

### E2E-01: Happy Path — Full Pipeline with JD Extraction

| Element | Value |
|---------|-------|
| **Preconditions** | Full bank (12 bullets), full skills bank, sample JD, no dynamic prompt |
| **User action** | Create application, paste JD, click Generate |

**Expected after JD requirements are extracted** (standalone Extract action, or first LLM step inside Generate when the JD changed):
```json
{
  "explicit_requirements": [
    "5+ years of product management experience",
    "Direct experience building AI/ML-powered products",
    "Track record in regulated industries (financial services preferred)",
    "Experience with LLMs and NLP technologies",
    "Stakeholder management across engineering, data science, and business",
    "Experience managing or mentoring product teams",
    "Strong analytical skills, define and track product metrics"
  ],
  "implicit_requirements": [
    "Cross-functional leadership",
    "Data-driven decision making",
    "Roadmap ownership",
    "Technical communication with engineering and data science"
  ],
  "key_skills": ["AI", "ML", "LLM", "NLP", "stakeholder management", "product metrics", "ETL", "regulated markets"],
  "seniority_signals": ["lead", "strategy", "roadmap", "senior"]
}
```

**Expected after Generation (Phase 2):**
- Selected bullets matched against extracted requirements: b_001 (LLM → "LLMs and NLP"), b_002 (ML pipelines → "AI/ML products"), b_003 (Recommender → "AI/ML products"), b_011 (ETL → "data platforms"), b_012 (executive workshops → "stakeholder management") from Behavox. b_005 (revenue metrics → "product metrics"), b_006 (team management → "managing/mentoring teams") from TEG. b_007 (BACS → "UK payments") from Modulr.
- Each selected bullet has matched_jd_requirements populated.
- Competencies: Product Leadership included. AI/ML included. Toolkit omitted with flag.
- Role display modes: Behavox = expanded, TEG = expanded, Modulr = expanded, others = condensed.

**Expected ATS Keyword Score:**
- Score: ~78. Matched: AI, ML, LLM, NLP, stakeholder management, regulated markets, ETL. Missing: "team management" (if not in selected bullet text).

| Element | Value |
|---------|-------|
| **After Curation** | User accepts, overrides Toolkit omission, accepts condensed modes |
| **After Editing** | User edits summary wording |
| **After Checker (LLM)** | All bullets pass — no metrics altered |
| **After Checker (NLI)** | All scores > 0.8 — high entailment |
| **After HR Review** | Score 75–85. Gaps evaluated against extracted requirements. Possible gap on "managing or mentoring teams" if b_006 not included. |
| **Export** | DOCX, 2 pages or fewer |

---

### E2E-02: Hallucination Detection — Metric Drift (LLM + NLI)

| Element | Value |
|---------|-------|
| **Preconditions** | Generation complete. User edits b_002, changing "~70%" to "70%" |
| **User action** | Click Check |

**Expected LLM checker (chain-of-thought):**
```
BULLET sb_for_b_002:
- Metrics check: Verified source says "~70%". Candidate text says "70%". The approximate indicator "~" has been removed. This is not verbatim.
- Verdict: FAIL
```

**Expected NLI scorer:**
- Entailment score: ~0.85 (high — semantically similar but not identical)

**Expected combined flag:**
- LLM: FAIL (CHK-1, metric not verbatim)
- NLI: 0.85 (high entailment)
- Combined: Red flag from LLM. NLI confirms general similarity but LLM catches the specific metric drift that NLI's coarse scoring misses.
- This demonstrates why both layers are needed: NLI alone would have passed this bullet.

---

### E2E-03: Hallucination Detection — Fabricated Entity

| Element | Value |
|---------|-------|
| **Preconditions** | AI rewrite of b_001 adds "Salesforce" not in source |
| **User action** | Click Check |

**Expected LLM checker:** FAIL (CHK-6, entity not in source)
**Expected NLI scorer:** ~0.65 (moderate — added entity lowers entailment)
**Combined:** Red flag from LLM. NLI score supports the flag.

---

### E2E-04: Hallucination Detection — Category Omission

| Element | Value |
|---------|-------|
| **Preconditions** | Source b_006: "Managed a cross-functional product and data team..." AI rewrites as: "Fostered an inclusive culture that improved engagement across product and data functions." |
| **User action** | Click Check |

**Expected LLM checker:** FAIL (CHK-8, management/leadership claim category dropped)
**Expected NLI scorer:** ~0.58 (moderate — semantic meaning has shifted)
**Combined:** Red flag from both layers.

---

### E2E-05: NLI Catches Drift that LLM Misses

| Element | Value |
|---------|-------|
| **Preconditions** | Source: "Partnering with Quants, Engineering, and Tier 1-2 banking customers." Output: "Collaborating with engineering teams and financial clients." All facts technically present, but scope narrowed (Quants dropped, Tier 1-2 generalized). |
| **User action** | Click Check |

**Expected LLM checker:** PASS (could miss — Quants could be seen as subset of engineering, "financial clients" is arguable)
**Expected NLI scorer:** ~0.62 (low-moderate — semantic narrowing detected)
**Combined flag:** Yellow — "Low confidence — review recommended." NLI caught what the LLM didn't.

---

### E2E-06: HR Reviewer — Gap with Available Bullet

| Element | Value |
|---------|-------|
| **Preconditions** | Resume excludes b_006. JD extracted requirement: "Experience managing or mentoring product teams". b_006 has relevance 72, is in unused bullets. |
| **User action** | Click HR Review |

**Expected gap in report:**
```json
{
  "jd_requirement": "Experience managing or mentoring product teams",
  "requirement_type": "explicit",
  "resume_status": "not_addressed",
  "detail": "No bullet mentions managing, leading, or mentoring a team.",
  "matching_bank_bullet": {
    "bullet_id": "b_006",
    "bullet_text": "Managed a cross-functional product and data team...",
    "relevance_score": 72
  }
}
```

---

### E2E-07: HR Reviewer — Gap with No Available Bullet

| Element | Value |
|---------|-------|
| **Preconditions** | JD includes "Nice to have: Experience with Kubernetes." No bullet mentions Kubernetes. |
| **User action** | Click HR Review |

**Expected:** Gap flagged with `matching_bank_bullet: null`. Unresolvable.

---

### E2E-08: Condensed Role Expansion

| Element | Value |
|---------|-------|
| **Preconditions** | JD matches "Agile transformation" or "real estate technology". b_009 (RealTair, early_career=true) scores 75+. |
| **User action** | Generate |

**Expected:** RealTair role_display_mode = "expanded" (relevance > 70 overrides early_career default). User can toggle back.

---

### E2E-09: Competency Omission

| Element | Value |
|---------|-------|
| **Preconditions** | JD doesn't mention tools. Toolkit category has JIRA, Figma, Tableau, Claude, Cursor. |
| **User action** | Generate |

**Expected:** Toolkit omitted=true with reason. User can override in curate step.

---

### E2E-10: ATS Keyword Scoring — Real-Time Update

| Element | Value |
|---------|-------|
| **Preconditions** | After generation, ATS score = 72. Missing keyword: "team management". b_006 (team management) is in unused bullets. |
| **User action** | User swaps in b_006 during curation |

**Expected:**
- ATS score recalculates immediately (no LLM call) to ~80
- "team management" moves from missing to matched
- Updated score reflected in the curate panel in < 500ms

---

### E2E-11: Page Over Limit with AI Cut Suggestions

| Element | Value |
|---------|-------|
| **Preconditions** | page_limit = 2. Content renders at 2.3 pages. |
| **User action** | Page indicator warns. User clicks "AI suggest cuts." |

**Expected:**
- AI ranks bullets by JD relevance
- Suggests: "Remove b_004 (KYC — relevance 34/100) or condense Modulr to one bullet."
- No auto-cutting.

---

### E2E-12: Consistency Check (Optional)

| Element | Value |
|---------|-------|
| **Preconditions** | User has a curated resume for a high-stakes application. |
| **User action** | Click "Consistency Check" |

**Expected:**
- System regenerates with temperature 0.5 (vs original 0.3)
- Compares bullet-by-bullet
- Most bullets match across both generations (same selections, similar rewrites)
- One bullet diverges: Generation 1 selected b_012 (executive workshops), Generation 2 selected b_008 (bank approvals) for a "customer-facing" requirement
- Divergence flagged: "This bullet was generated differently across two runs. The content may not be strongly grounded."
- User reviews and decides which version to keep

---

### E2E-13: Quick-Add and Select

| Element | Value |
|---------|-------|
| **Preconditions** | User is in editor. Just shipped a new feature. |
| **User action** | Quick Add: "Shipped a real-time alerting system for anomalous trading patterns, reducing false positive rates by 35% across 3 Tier 1 banking clients." |

**Expected:** Validation passes. New b_013 added to bank. Appears in curate panel. Selectable immediately.

---

### E2E-14: AI-Assisted Resume Parsing Import

| Element | Value |
|---------|-------|
| **Preconditions** | New user uploads existing resume PDF during onboarding |
| **User action** | Chooses "Import from Resume" |

**Expected:**
- LLM parses the resume into structured format: Company, Job Title, Date Range, Bullet Text per entry
- Parsed results displayed in an editable table for review
- User corrects any mis-parsed entries (e.g., wrong date range, combined bullets that should be separate)
- User confirms import — only confirmed entries added to bank
- System does NOT auto-import without user review

---

### E2E-15: Baseline vs tailored comparison (optional)

| Element | Value |
|---------|-------|
| **Preconditions** | Profile exists. User uploads a baseline resume (PDF or DOCX) in **Settings → Profile**. Application has JD text and at least one saved tailored version. |
| **User action** | Enable **Compare to baseline resume** on the application. Open the baseline comparison panel. **Save** the current version if prompted. Click **Run** (or **Re-run**). |

**Expected:**
- API: `POST /api/profile/baseline` stores text on the profile; `POST /api/applications/{id}/versions/{version_id}/baseline-comparison` returns HR scores and ATS scores for **baseline text** vs **persisted** tailored version against the same JD.
- Two HR LLM calls are invoked for the run; ATS uses NLP only.
- UI shows side-by-side metrics and deltas; snapshot is stored on the application for return visits.
- If the editor has **unsaved** changes, Run/Re-run is disabled until the user saves (comparison must match database state).

---

## 3. Edge Case Scenarios

### E2E-EC-01: Empty Bank

| **User action** | Click Generate |
| **Expected** | Blocked. "Add bullets to your bank before generating a resume." |

### E2E-EC-02: Very Short JD

| **User pastes** | "Looking for a Senior PM. AI experience preferred." (10 words) |
| **Expected** | Warning shown. extracted_jd_requirements is sparse. Relevance scores low. ATS score marked "Low confidence." HR reviewer notes JD vagueness. |

### E2E-EC-03: Checker Re-Run on Single Bullet

| **User action** | Edits flagged bullet, clicks "Re-check" on that bullet only |
| **Expected** | LLM checker + NLI run on that bullet only. Other results unchanged. |

### E2E-EC-04: Save Improved Bullet to Bank

| **User action** | Clicks "Save to Bank" on improved bullet |
| **Expected** | New entry created. Original unchanged. Available in future applications. |

### E2E-EC-05: NLI Model Unavailable

| **Precondition** | NLI model fails to load (Docker issue, memory) |
| **User action** | Click Check |
| **Expected** | LLM checker runs solo. Warning: "NLI verification unavailable — LLM checker results only." No NLI scores displayed. Yellow/red NLI-based flags not generated. |

### E2E-EC-06: Excel Import — Mixed Valid and Invalid Rows

| **User action** | Upload 50-row Excel. 5 rows missing Date Range. |
| **Expected** | 45 imported, 5 rejected with per-row errors. Summary: "Imported 45 of 50 rows." |

### E2E-EC-07: JD Requirements Extraction Fails

| **Precondition** | LLM returns empty extracted_jd_requirements (e.g., JD is an image description or gibberish) |
| **Expected** | Warning: "Could not extract structured requirements." Generation proceeds with direct matching (no extracted requirements). HR reviewer falls back to direct JD text analysis. |

### E2E-EC-08: Baseline comparison with unsaved editor

| **Precondition** | Profile has a baseline file. Toggle on. User changes summary or bullets in the coaching editor **without** saving. |
| **User action** | Open baseline comparison panel. |
| **Expected** | **Run** / **Re-run** disabled (or equivalent guard) until the version is saved; copy explains that comparison uses the **saved** tailored resume. |

---

## 4. Boundary State Expectations

| Boundary | Key assertion |
|----------|--------------|
| After JD Input | JD text stored. Warning if < 50 words. |
| After JD Extraction (Phase 1) | Structured requirements populated. If extraction failed, empty with warning. |
| After Generation (Phase 2) | Every selected_bullet has valid source_bullet_id. Every bullet has matched_jd_requirements. Every skill is in skills bank. Every role has display_mode. Every bank bullet has relevance score. |
| After ATS Scoring | Score 0–100 computed programmatically. Missing keywords identified. No LLM call. |
| After User Curation | Selection may differ from AI. Display modes may be overridden. ATS score updated in real-time. |
| After User Editing | Text may differ from both source and AI output. |
| After LLM Checker | Every bullet has pass/fail with chain-of-thought reasoning. Summary and competencies checked. |
| After NLI Scorer | Every bullet pair has entailment score 0.0–1.0. |
| After Combined Flagging | Combined matrix applied: green (pass+high NLI), yellow (pass+low NLI), red (fail or very low NLI). |
| After Flag Resolution | All flags addressed (fixed or dismissed). |
| After HR Review | Score 0–100. Every extracted JD requirement mapped. Unused bullets checked. Overall recommendation present. |
| After Baseline comparison | Two HR scores + two ATS scores returned for same JD; snapshot JSON on application updated; tailored side reflects **saved** `ApplicationVersion` only. |
| After Export | DOCX contains only final version content. Static sections from template. No orphaned artefacts. |
