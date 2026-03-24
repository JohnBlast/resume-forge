# ResumeForge — Business Case Overview

**Purpose:** High-level overview for business case review, competitive positioning, and product effectiveness assessment.  
**Version:** 1.0 | **Date:** March 2026

---

## 1. Problem Statement

### The Core Pain

Tailoring a resume for each job application is **time-consuming and inconsistent**. The manual process of:

- Selecting which experience bullets to include
- Matching tone and keywords to each job description
- Reformulating bullets for relevance
- Reformatting across applications

…creates friction that leads to either **generic, one-size-fits-all applications** (lower interview rates) or **hours of effort per role** (lower application volume).

### The AI Resume Tool Failure

Existing AI resume tools are typically **cloud-hosted SaaS products** that:

- **Lack hallucination guards** — they routinely fabricate or embellish metrics, achievements, and technologies
- **Give users no control** — black-box generation with little transparency or configurability
- **Expose sensitive data** — job seekers’ full work history and personal details are sent to third-party servers
- **Offer no verification** — there is no way to confirm that AI output traces back to verifiable source material

**Result:** Users risk their credibility. A fabricated metric or invented technology on a resume can cost an offer, damage reputation, or create legal exposure.

---

## 2. What ResumeForge Solves

ResumeForge is a **locally-run, single-user AI career coach** that enables job hunters to:

1. **Maintain a verified content bank** — a Bullet Bank and Skills Bank as the single source of truth for experience and competencies
2. **Generate tailored resume drafts in under 15 minutes** — paste a job description, get AI-recommended bullets, summary, and skills matched to that role
3. **Verify every claim** — a hybrid hallucination checker (LLM + local NLI) ensures no AI-generated content appears without tracing to a verified bank entry
4. **Optimize for ATS** — real-time keyword match scores during curation, before submission
5. **Receive honest, critical feedback** — an adversarial HR reviewer roleplays a skeptical hiring manager and surfaces gaps before the user applies
6. **Retain full control** — all data stays local; users approve every AI recommendation; prompts are editable

---

## 3. Target User

- **Job hunters** applying to multiple roles and tailoring each application
- **Technically comfortable** enough to run a local Docker app (or willing to follow setup instructions)
- **Privacy-conscious** or working with sensitive employers (e.g., government, defense, healthcare)
- **Quality-focused** — willing to spend time curating and verifying rather than trusting a black-box output

---

## 4. Key Functionality

### Content Management

| Capability | Description |
|------------|-------------|
| **Bullet Bank** | Master library of experience bullets. Import via Excel/CSV. Add/edit manually. Never modified by AI. |
| **Skills Bank** | Competencies tagged to categories. Source of truth for skills section. |
| **Few-Shot Examples** | User-editable weak→strong bullet pairs that calibrate AI generation quality. |
| **Profile & Preferences** | Target titles, industries, tone, page limit, emphasis themes — all feed into standing rules for every generation. |

### Generation Pipeline

| Stage | What Happens |
|-------|--------------|
| **JD Extraction** | AI parses the job description into structured requirements (explicit, implicit, skills, seniority signals). |
| **Bullet Selection & Rewriting** | AI selects relevant bullets from the bank, rewrites for tone and keywords, preserves metrics verbatim. |
| **Relevance Ranking** | All bank bullets scored 0–100 against the JD; user can swap selections. |
| **ATS Keyword Score** | Programmatic NLP (no LLM) extracts keywords from JD and scores match; updates in real time during curation. |
| **User Curation** | User accepts, swaps, adds, or removes bullets; overrides competency omissions. |
| **Inline Editing** | User edits summary, bullets, competencies; can request AI-assisted bullet improvement. |

### Verification & Review

| Feature | Purpose |
|---------|---------|
| **Hallucination Checker** | Two layers: (1) LLM chain-of-thought audit per bullet against source, (2) local NLI entailment model for semantic consistency. Flags metrics not in source, invented entities, or semantic drift. |
| **HR Reviewer** | Skeptical hiring manager roleplay. Scores fit 0–100, identifies gaps against extracted JD requirements, recommends unused bank bullets to close gaps. |
| **Consistency Check** (optional) | Dual-generation comparison — same inputs, different temperature — flags divergent outputs for extra confidence on high-stakes applications. |
| **Baseline Comparison** (optional) | Compare user’s pre-existing resume vs. AI-tailored version using same JD (HR + ATS side-by-side). |

### Output & Export

- **In-app copy** — primary workflow; user copies tailored content from the UI
- **Optional Google Docs export** — creates a formatted doc on the user’s Drive (requires OAuth setup)
- No DOCX/PDF template export in-app (removed in career-coach mode)

---

## 5. Differentiators & Competitive Position

| Dimension | ResumeForge | Typical AI Resume Tools |
|-----------|-------------|-------------------------|
| **Deployment** | Local (Docker). Data never leaves the machine except optional Google export. | Cloud SaaS. User data stored on vendor servers. |
| **Hallucination Handling** | Hybrid LLM + NLI checker; every claim must trace to verified source. | Typically none or minimal; output often unverified. |
| **User Control** | Editable prompts, explicit approval at each stage, source citation on hover. | Black-box; limited transparency or configurability. |
| **Verification** | LLM audit + local entailment scoring; flags before export. | Rarely offered. |
| **ATS Optimization** | Real-time keyword scoring during curation (NLP, no LLM). | Often included but not always integrated into curation flow. |
| **HR Perspective** | Adversarial reviewer; critical, gap-focused feedback. | Rare or generic “tips” rather than structured evaluation. |
| **Content Ownership** | Banks are immutable; AI tailoring at application level only. | Varies; some tools overwrite or blend user content. |
| **Cost Model** | User pays LLM APIs directly (~$0.40–0.60 per full run). No subscription. | Typically subscription or per-export fees to vendor. |

---

## 6. Effectiveness & Success Criteria

### Accuracy

- No AI-generated bullet may contain a metric, figure, or entity not in the source bank.
- LLM checker targets ≥95% detection of fabricated metrics; NLI scorer targets ≥90% flagging of semantically drifted bullets.
- Combined checker aims for &lt;10% false negatives on test scenarios.

### Traceability

- Every output bullet shows its source on hover.
- Every checker flag includes a specific reason.
- Every HR gap references the extracted JD requirement it maps to.

### Performance

- Full generation pipeline: &lt;60 seconds.
- Checker (LLM + NLI): &lt;30 seconds.
- HR reviewer: &lt;45 seconds.
- ATS score: &lt;500ms during curation.

### Usability

- Time from pasting JD to export-ready resume: **under 15 minutes** for a returning user.
- Onboarding (profile + bank import): **under 30 minutes**.

---

## 7. Design Principles (Constitution)

1. **User as Final Authority** — AI suggests; user decides. No auto-apply.
2. **Source of Truth is Sacred** — Banks are immutable; all output traces to verified entries.
3. **Specification-First** — Requirements drive implementation; edge cases have explicit behavior.
4. **Incremental Delivery** — MVP scope explicit; v2 features do not compromise v1 architecture.
5. **Accuracy Over Speed** — Checker errs toward false positives; better to flag a correct bullet than miss a hallucination.

---

## 8. Current Scope & Gaps

### Implemented (MVP)

- Profile, Bullet Bank, Skills Bank, Few-Shot CRUD
- Application CRUD, versioning, dashboard (Kanban + list)
- Two-phase generation (JD extraction + bullet selection/rewrite)
- ATS scoring, hybrid checker (LLM + NLI), HR reviewer
- Consistency check, baseline comparison
- Copy-to-clipboard, Save to Bank, Quick Add Bullet
- Optional Google Docs export

### Known Gaps (vs. PRD)

- **HR quick-swap** — one-click “add this bullet” from recommendations (currently requires manual curate step)
- **AI cut suggestions** — when over page limit (page indicator exists; no ranked cut suggestions)
- **Re-check single bullet** — checker runs on full version only; no per-bullet re-check
- **Tracked changes accept/revert** — diff view exists; per-bullet accept/revert not implemented
- **Keyboard shortcuts** — not implemented

---

## 9. Summary for Business Case Review

**Problem:** Job seekers need to tailor resumes per application but face a choice between generic submissions and hours of manual work. AI resume tools often fabricate content and expose sensitive data.

**Solution:** ResumeForge runs locally, uses a verified content bank as the sole source of truth, and applies a multi-stage AI pipeline with hybrid hallucination checking and adversarial HR review. The user approves every output; no claim reaches an employer without traceability.

**Positioning:** Privacy-first, accuracy-first, user-controlled. Appeals to job hunters who value verification over convenience and are willing to run a local app.

**Trade-offs:** Requires setup (Docker, API keys). No cloud sync or multi-device access. Optional export paths (Google Docs) require additional configuration. Single-user; no team or recruiter features.
