# ResumeForge — Product Requirements Document

**Version:** 2.1
**Author:** John Herrera
**Status:** Draft
**Last Updated:** March 2026

### Implementation Status

MVP features are implemented. See **`PROJECT_STATUS.md`** for current state, architecture, and §13 for **gaps vs PRD** (HR quick-swap, AI cut suggestions, re-check single bullet, tracked changes, etc.). Summary: Backend APIs complete (profile, banks, applications, generation, checker, HR review, optional **baseline vs tailored comparison** — profile-stored baseline + per-application toggle, Google Docs export where configured). Frontend complete (Dashboard, Bullet Bank, Skills Bank, Settings, Application Workspace with Edit/Preview). **Onboarding wizard removed** — profile creation/editing, import, skills, and template are consolidated in Settings → Profile. Single-user, no auth.

---

# ━━━ STARTER: Core Sections ━━━

## 1. Overview

### Product Context

ResumeForge is a locally-run web application that helps job hunters generate tailored resumes for each job application. The user maintains a verified Bullet Bank and Skills Bank as their single source of truth. When applying for a role, they paste a job description, and a multi-stage AI pipeline generates a tailored resume — selecting relevant bullets, rewriting for tone, checking for hallucinations via both LLM and NLI verification, and providing an adversarial HR review — all before the user enters a full inline editor to make final decisions.

The app runs via Docker Compose on the user's machine. All data stays local. The user controls every AI interaction through editable prompt configuration and explicit approval at each stage.

### Problem Statement

Tailoring a resume for each job application is time-consuming and inconsistent. The manual process of selecting relevant experience, matching tone to a job description, and reformatting to fit a template creates friction that results in either generic applications or hours of effort per role. Existing AI resume tools are cloud-hosted SaaS products that lack hallucination guards, give the user no control over AI behaviour, and routinely fabricate or embellish metrics and achievements.

### Primary Goal (MVP)

Enable a job hunter to:
- Maintain a structured, validated bank of experience bullets and skills as their single source of truth
- Paste a job description and generate a tailored resume draft in under 15 minutes
- Verify that every AI-generated claim traces to a verified source with no fabricated metrics
- See real-time ATS keyword match scores during curation, before the full HR review
- Receive honest, critical HR-perspective feedback on resume-JD fit before applying
- Curate, edit, and export a polished DOCX resume with full control over every bullet

### Core Capability

The product uses a multi-stage LLM pipeline: (1) **JD requirements extraction** (dedicated LLM call when the JD changed or no cached extraction) followed by **tailoring** (select/rewrite bullets to match those requirements; one LLM call — or only tailoring when a stored JD hash matches), (2) a hybrid hallucination checker combines LLM chain-of-thought auditing with lightweight NLI entailment scoring, (3) an adversarial HR reviewer scores fit and surfaces gaps. Between stages, the user curates and edits. Real-time ATS keyword scoring provides instant feedback during curation. The pipeline is bracketed by strict source tracing — nothing outside the banks can appear in a generated resume.

### Out of Scope (MVP)

- Cloud hosting or multi-user support
- Integration with job boards or ATS systems
- Automated job application submission
- Multiple resume templates (v2)
- Cover letter generation with tone capture (v2)
- Agentic job application form answering (v2 — separate workstream)

---

## 2. Target Users

### Job Hunter (Single User)

**Capabilities:**
- Complete onboarding profile and configure standing preferences
- Import bullets via Excel template or AI-assisted resume parsing
- Add, edit, and delete bullets in the Bullet Bank
- Maintain a Skills Bank of competencies tagged to categories
- Upload a DOCX resume as the visual template
- Create applications, paste job descriptions, generate tailored resumes
- Curate bullet selection via relevance ranking with real-time ATS keyword scores
- Edit all content inline with AI-assisted bullet improvement
- Trigger hallucination checker (LLM + NLI) and HR reviewer on demand
- Optionally run a consistency check (dual-generation comparison) for high-stakes applications
- Optionally upload a **baseline resume** once in Settings → Profile and, per application, compare it to the tailored version (HR + ATS side-by-side)
- Export to DOCX or PDF (or Google Docs where integrated)
- Edit all prompt configuration (static prompt, dynamic prompt, few-shot examples)

**Restrictions:**
- Cannot bypass the hallucination checker — it must run before export (user can dismiss flags but cannot skip the check)
- Cannot generate a resume without at least one bullet in the bank and a pasted JD

---

## 3. User Journeys

### Journey 1: First-Run Onboarding

**Intent:** Set up the app for first use — profile, template, and bullet bank.

**Flow:**
1. User launches the app via Docker Compose
2. User completes the onboarding form (name, contact, target titles, industries, seniority, employment type, emphasis preferences, tone, output preferences)
3. System auto-generates the static prompt from onboarding answers
4. User chooses import method:
   - **Option A (Excel):** Downloads the Excel template, fills it in, uploads CSV/XLSX. System validates row-by-row with per-row error messages.
   - **Option B (Resume parsing):** Uploads an existing resume (DOCX/PDF). System uses an LLM to parse it into structured bank format (Company, Job Title, Date Range, Bullet Text). User reviews and corrects the parsed output before confirming import.
5. User reviews the imported bank and fixes any issues
6. User adds skills to the Skills Bank, tagged to categories
7. User uploads their existing resume as a DOCX template
8. System validates fonts against the whitelist; rejects with a clear error if unsupported fonts are found
9. System parses the DOCX structure (section order, formatting, layout)

**Outcome:** User has a configured profile, populated bullet bank, skills bank, and validated DOCX template. Ready to create their first application.

### Journey 2: Generate a Tailored Resume

**Intent:** Create a tailored resume for a specific job application.

**Flow:**
1. User creates a new application (company name + role title)
2. User pastes the job description into a free-text field (no validation on structure — AI works with whatever is pasted)
3. If pasted content is very short (< 50 words), system warns: "This JD may not contain enough detail for effective tailoring. Consider pasting the full posting."
4. User optionally writes a dynamic prompt for this specific application
5. User clicks Generate
6. System sends the JD, full bullet bank, skills bank, static prompt, dynamic prompt, few-shot examples, user profile, and parsed resume structure to the generation LLM
7. AI first extracts JD requirements as a structured list (explicit requirements, implicit requirements, key skills, seniority signals), then selects and rewrites bullets matched against that extracted list
8. System computes ATS keyword match score (programmatic NLP — no LLM needed) by extracting keywords from the JD and checking presence in selected bullets and competencies
9. System displays the relevance ranking panel: all bank bullets ranked by JD relevance with scores, AI selections highlighted, remaining relevant bullets available for swap-in. ATS keyword match score displayed prominently with missing keywords highlighted.
10. User curates: accepts, swaps, adds, or removes bullets; toggles roles between condensed/expanded; overrides competency category omissions. ATS score updates in real-time as selections change.
11. User enters the inline editor with the curated draft
12. User edits: modifies bullets, rewrites the summary, adjusts competencies, reviews diffs against source bullets, verifies citations on hover
13. User optionally requests AI improvement on individual bullets (with optional instructions); improved bullets are checked automatically
14. User clicks Check when satisfied with edits
15. Hallucination checker runs two layers in parallel:
    - **LLM checker:** Chain-of-thought reasoning per bullet, then structured pass/fail JSON (two-phase within a single call using extended thinking, or two sequential calls)
    - **NLI scorer:** Lightweight entailment model scores each bullet pair (source vs output) for semantic consistency (0.0–1.0)
16. Results displayed: LLM pass/fail per bullet with flag reasons inline, NLI entailment scores shown as a confidence bar per bullet. Bullets where LLM passes but NLI scores < 0.7 are flagged as "low confidence — review recommended."
17. User reviews and addresses flags (edit the bullet or dismiss after manual review)
18. User clicks HR Review
19. HR reviewer runs on the checked version — scores fit, surfaces gaps, identifies unused bank bullets that could close gaps, recommends condensed/expanded changes
20. HR report displayed: overall score, category breakdown, gap list with specific JD requirements (from the extracted requirements list), ranked recommendations, overall recommendation (apply as-is / apply with revisions / significant gaps — review before applying)
21. User addresses recommendations: quick-swaps bullets in the editor for minor changes, returns to curate step for major changes
22. User monitors page length indicator; optionally triggers AI-assisted cut suggestions when over limit
23. User exports to DOCX or PDF

**Outcome:** A tailored, hallucination-checked, HR-reviewed resume exported and ready to submit.

### Journey 3: Iterate on an Existing Application

**Intent:** Refine a previous generation within the same application.

**Flow:**
1. User opens an existing application from the dashboard
2. User reviews the current version and HR report
3. User updates the dynamic prompt with new instructions
4. User either regenerates (creates a new version) or makes manual edits (auto-versioned on save)
5. Pipeline repeats from the appropriate step
6. Prior versions remain viewable — user can compare or revert

**Outcome:** Refined resume version within the same application workspace, with full version history preserved.

### Journey 4: Quick-Add Bullet from Application Editor

**Intent:** Add a new bullet to the bank without leaving the application workflow.

**Flow:**
1. User is in the inline editor working on an application
2. User clicks "Quick Add Bullet" action
3. A modal appears with fields: Company, Job Title, Date Range, Bullet Text
4. User fills in the details and saves
5. System validates the entry (same rules as bank import)
6. Bullet is added to the bank immediately
7. User can now select the new bullet in the current application

**Outcome:** Bank updated without leaving the application context.

### Journey 5: Save Improved Bullet to Bank

**Intent:** Promote an AI-improved bullet from an application back to the bank.

**Flow:**
1. User has an AI-improved bullet in the editor that they're satisfied with
2. User clicks "Save to Bank" on that bullet
3. System adds the improved bullet as a new entry in the bank (does not overwrite the original)
4. Original source bullet remains unchanged in the bank

**Outcome:** Bank enriched with a proven, polished bullet without modifying the original source.

### Journey 6: High-Stakes Consistency Check (Optional)

**Intent:** Extra verification for an important application by checking generation consistency.

**Flow:**
1. User has a curated and edited resume they want extra confidence in
2. User clicks "Consistency Check" (optional, clearly labelled as additional cost)
3. System regenerates the resume with the same inputs but slight temperature variation
4. System compares the two generations bullet-by-bullet, flagging any bullets where the two versions diverge significantly (different metrics cited, different claims made, different bullet selections)
5. Divergent bullets are flagged: "This bullet was generated differently across two runs — the content may not be strongly grounded in the source."
6. User reviews divergent bullets and decides whether to keep, edit, or replace

**Outcome:** Higher confidence that the generated content is grounded rather than a one-off creative interpolation by the LLM.

### Journey 7: Baseline vs tailored comparison (optional)

**Intent:** Compare a pre-existing “baseline” resume the user already had against the AI-tailored version for the same job, using the same JD.

**Flow:**
1. User uploads a baseline resume (PDF or DOCX) in **Settings → Profile** (one file per profile; may be replaced or removed)
2. For a given application, user turns on **Compare to baseline resume** in the JD section (or follows the link to Settings if no file is uploaded yet)
3. User generates and edits the tailored resume as usual; **saves** the version they want to compare
4. User opens the baseline comparison panel and runs **Run** or **Re-run** — system scores baseline text and the **saved** tailored version with HR review + ATS against the same JD
5. User reviews side-by-side scores, deltas, and keyword differences; may re-run after further saves

**Outcome:** Evidence of how much the tailored resume improves (or not) versus the user’s original for that role, without a separate baseline per application.

---

## 4. Functional Requirements

### Onboarding & Profile

- System shall present an onboarding form on first launch capturing: full name, location, contact details, target job titles, target industries, target seniority level (IC / Leadership / Either), employment type (Full-time / Contract / Either), top 3 skills/themes to emphasise, exclusions, preferred tone (Formal / Confident & direct / Conversational), default max bullets per role, page limit (1 or 2 pages), primary export format (DOCX / PDF)
- System shall auto-generate the static prompt from onboarding answers on save
- System shall allow the user to edit all profile fields and the static prompt directly in Settings at any time

### Bullet Bank

- System shall provide a downloadable Excel template with required columns: Company, Job Title, Date Range, Bullet Text
- System shall accept CSV or XLSX uploads and validate row-by-row
- System shall reject rows missing required fields with per-row error messages (e.g., "Row 14: missing Date Range")
- System shall warn on bullets exceeding 300 characters (not reject)
- System shall support AI-assisted resume parsing: accept a DOCX or PDF upload, use an LLM to extract structured bullet data, present parsed results for user review and correction before confirming import
- System shall allow manual add, edit, and delete of individual bullets at any time
- System shall provide a Quick Add Bullet action accessible from within the application editor
- System shall support a one-click "Save to Bank" action for improved bullets in the application editor, creating a new bank entry without modifying the original
- System shall support an `early_career` flag on any role that groups flagged roles under an "Early Career" heading and defaults them to condensed display mode
- System shall never modify bank entries during AI generation or editing — all tailoring happens at the application level

### Skills Bank

- System shall maintain a separate Skills Bank: a flat list of skills/competencies, each tagged to a category (user-defined categories, e.g., "Product Leadership & Strategy", "AI/ML & Technical Execution", "Toolkit")
- System shall allow the user to add, edit, delete skills and manage categories at any time
- System shall provide the full skills bank to the generation LLM for competency section tailoring

### Resume Template (DOCX)

- System shall accept a single DOCX upload as the visual and structural template for all generated output
- System shall scan the uploaded DOCX for declared fonts and reject any file using fonts outside the supported whitelist: Arial, Calibri, Times New Roman, Georgia, Helvetica, Garamond, Cambria, Gill Sans, Trebuchet MS, Verdana
- System shall parse the DOCX structure to identify: section order, formatting styles, header/footer content, competencies table structure
- System shall classify sections as AI-writable (summary, experience bullets, competencies) or static pass-through (education, contact details)
- System shall display static pass-through sections in the UI with a clear "AI will not modify" label
- System shall pass through unmapped sections as-is from the template, or omit them with a note in the editor

### Prompt Configuration

- System shall maintain a Static Prompt: standing rules auto-generated from the onboarding form, editable directly in Settings, covering tone, emphasis, exclusions, anti-hallucination rules, and output format
- System shall provide a Dynamic Prompt: a free-text field on the generate screen, scoped to a single application, not persisted after generation
- System shall maintain a Few-Shot Examples section in Settings: pre-populated with default weak→strong bullet pairs, editable by the user (add, edit, delete)
- System shall inject both prompts and few-shot examples into every generation call
- System shall use XML-tagged sections in all prompts per Anthropic best practices (`<rules>`, `<bullet_bank>`, `<job_description>`, `<examples>`, etc.) for unambiguous parsing
- System shall support multi-provider configuration: each AI task (generation, checker, reviewer) can be set to use Anthropic (Claude) or OpenAI (GPT-4o) via Settings, defaulting to Claude

### Resume Generation

- System shall accept a job description as free-text input with no structural validation
- System shall warn if the pasted JD is under 50 words
- System shall send to the generation LLM: JD, full bullet bank, full skills bank, static prompt, dynamic prompt, few-shot examples, user profile, and parsed DOCX structure
- JD requirements shall be extracted as a structured list (explicit requirements, implicit requirements, key skills, seniority signals, valued adjacent capabilities) before or as part of tailoring. **Implementation:** extraction uses `generation_extract_v1.txt` and persists `ExtractedJDRequirements`; tailoring uses `generation_phase2_v1.txt` with structured requirements injected (cold path: two sequential LLM calls). If the stored JD hash matches the current JD, extraction is skipped (warm path: one tailoring LLM call). A legacy single-template combined prompt (`generation_v1.txt`) may exist for reference/tests but is not required for the main path.
- System shall receive from the LLM: extracted JD requirements, selected bullets per role with source IDs, rewritten bullets, tailored summary paragraph, filtered/reordered competencies with omission flags, and condensed/expanded recommendation per role
- System shall persist the extracted JD requirements for use by the HR reviewer (it evaluates gaps against this list)
- System shall display a relevance ranking panel showing all bank bullets ranked by JD relevance with scores, AI selections highlighted, and remaining relevant bullets available for user swap-in
- System shall allow the user to curate: accept, swap, add, or remove bullets; toggle roles between condensed/expanded; override competency category omissions
- System shall auto-generate a one-liner for condensed roles from the highest-ranked bullet for that role

### ATS Keyword Scoring

- System shall extract keywords from the JD using programmatic NLP (spaCy entity extraction + TF-IDF on noun phrases) — no LLM call required
- System shall compute an ATS keyword match score (0–100) by checking keyword presence across selected bullets, summary, and competencies
- System shall display the ATS score in the curate panel, updating in real-time as the user swaps bullets in or out
- System shall highlight missing keywords with specific labels (e.g., "Missing: stakeholder management, ML pipelines")
- System shall surface the ATS score alongside the HR reviewer score on the application dashboard

### Condensed/Expanded Display

- System shall support a per-role, per-application display mode toggle: condensed (one auto-generated line) or expanded (full bullets)
- System shall allow the AI to recommend condensed vs expanded per role based on JD relevance and page budget
- System shall allow the user to override the AI's recommendation for any role
- Roles flagged `early_career` shall default to condensed mode but can be toggled to expanded

### Hallucination Checker (Hybrid: LLM + NLI)

- System shall run the checker on the user's edited version (not the AI's first draft) when triggered by the user
- System shall execute two verification layers in parallel:

**Layer 1 — LLM Checker (Chain-of-Thought):**
- Uses a two-phase approach: Phase 1 generates free-text reasoning comparing each output bullet against its source (chain-of-thought). Phase 2 converts reasoning into structured pass/fail JSON. This may be implemented as extended thinking within a single call or as two sequential calls.
- Audits every experience bullet against its source bank bullet: all numbers, metrics, and figures must exist verbatim in the source; all claims must trace to the source; no company, product, or technology may be named that does not appear in the source; claim category preservation — flag when a rewrite drops a category of claim (leadership, team size, budget, timeline) even if remaining facts are accurate
- Audits every summary paragraph claim against the bank and user profile
- Audits every competency in the output against the Skills Bank
- Uses "verified source" and "candidate text" framing in the prompt to bias the checker toward treating the source as ground truth
- When using Anthropic Claude, leverages the Citations API to get machine-verifiable source references where available

**Layer 2 — NLI Entailment Scorer:**
- Runs a lightweight NLI model locally (e.g., fine-tuned ModernBERT or cross-encoder) on each (source bullet, output bullet) pair
- Returns an entailment score (0.0–1.0) per pair
- Fast and cheap — no LLM call required
- Acts as an independent signal: catches obvious semantic drift that the LLM checker might miss, and provides a quantitative confidence score

**Combined results:**
- System shall present LLM pass/fail per bullet with specific flag reasons inline; failed items displayed in red
- System shall display NLI entailment score as a confidence bar per bullet
- System shall flag bullets where LLM passes but NLI score < 0.7 as "Low confidence — review recommended" (yellow)
- System shall flag bullets where NLI score < 0.5 regardless of LLM result as "Likely drift — action required" (red)
- System shall allow the user to dismiss a flag after manual review
- System shall re-run on individual bullets only when manually requested by the user
- System shall default to Sonnet for the LLM checker; Haiku may be used if validated through testing

### HR Reviewer

- System shall run the HR reviewer on the checked version when triggered by the user
- System shall roleplay as a skeptical, critical HR reviewer and hiring manager — not a helpful assistant
- System shall evaluate against the extracted JD requirements list (from generation Phase 1): keyword and skill match, seniority and scope signals, explicit and implicit JD requirements not addressed, unused bank bullets that could close gaps (using the relevance ranking), overall fit score 0–100 with category breakdown
- System shall produce a report: overall score, category breakdown, gap list with specific JD requirement and resume status and any matching bank bullet, ranked actionable recommendations, overall recommendation (apply as-is / apply with revisions / significant gaps — review before applying)
- System shall use the relevance ranking (not the full raw bank) as context: top-ranked bullets plus any the AI did not select, to manage context window effectively
- System shall be explicitly prompted to be direct and critical — no softening, no encouragement

### Baseline vs tailored comparison (optional)

- System shall allow the user to upload **one** pre-existing resume file (PDF or DOCX) as a **baseline** in **Settings → Profile**, stored on the user profile (not per application). The user may remove or replace it at any time.
- System shall provide a per-application **Compare to baseline resume** toggle (in the JD area). When no baseline file exists, the UI shall link to Settings rather than implying a per-application upload.
- When the toggle is on and a baseline file exists, the application workspace shall expose a **baseline comparison** action that runs **HR review + ATS scoring** on both: (1) extracted text from the profile baseline file against the current JD, and (2) the **saved** tailored resume version the user is comparing (same `version_id` as persisted in the database).
- System shall use two HR reviewer LLM calls for each comparison run (baseline text uses the baseline-oriented prompt; tailored uses the standard structured resume prompt). ATS scoring shall remain programmatic (no LLM).
- System shall persist the last comparison result on the application for quick display; re-runs shall replace the prior snapshot.
- System shall require the tailored content to be **saved** before running or re-running comparison when the editor has unsaved changes, so scores always reflect persisted state.

### Consistency Check (Optional)

- System shall offer an optional "Consistency Check" for high-stakes applications
- System shall regenerate the resume with the same inputs but temperature variation (0.5 vs original 0.3)
- System shall compare the two generations bullet-by-bullet, flagging divergent selections or rewritten text
- System shall present divergent bullets with both versions for user comparison
- System shall clearly label this as an optional, additional-cost feature ($0.40–0.60 extra per run)

### Inline Editor

- System shall allow inline editing of all AI-writable sections: summary, bullets per role, competencies
- System shall display static pass-through sections (education, contact details) as read-only with "AI will not modify" labels
- System shall support AI-assisted bullet improvement: user selects a bullet, optionally provides instructions, AI rewrites, checker runs automatically on the improved bullet
- System shall show tracked changes per bullet: diff against source (additions green, removals red strikethrough); user can accept or revert
- System shall display source bank bullet on hover for any output bullet (citation)
- System shall display checker flags (red) and NLI confidence warnings (yellow) with flag reason; dismissable after manual review
- System shall display the HR report as a collapsible panel; actionable recommendations link to the relevant bullet or section; quick-swap bullets from recommendations without returning to curate step
- System shall display a live page length indicator that warns when content exceeds the configured page limit
- System shall offer AI-assisted cut suggestions when over the page limit: rank bullets by JD relevance and suggest which to remove or condense
- System shall auto-version on every save (not just on AI generation)

### Applications & Versioning

- System shall create each job application as an independent workspace containing: company name, role title, date created, status, JD text, extracted JD requirements, dynamic prompt, optional **baseline comparison** toggle and last comparison snapshot, generated resume, curated selections, checker results, NLI scores, HR report, ATS score, and export
- System shall support application statuses: Draft / Applied / Interview / Rejected (manually set by user)
- System shall display a visual nudge on the dashboard when an application has not been updated in 14+ days ("Still active?")
- System shall preserve full version history: every generation and every save creates a new version; prior versions viewable; user can compare or revert
- System shall display an application dashboard as the home screen in a Kanban-style layout with columns for each status (Draft, Applied, Interview, Rejected), showing company, role, date, latest HR score, and ATS score per card. A table/list view shall also be available as an alternative.

### Export

- System shall export to DOCX by injecting the final content into the user's uploaded DOCX template structure
- System shall export to PDF via ReportLab (pure Python; no system dependencies)
- System shall fall back to user instruction: "Open the exported DOCX and print to PDF via Word or Google Docs" if PDF rendering is unsatisfactory

---

## 5. Data & Domain Concepts

### UserProfile

The user's standing configuration, auto-populated from onboarding, editable in Settings.

**Fields:** `profile_id`, `full_name`, `location`, `email`, `phone`, `linkedin_url`, `target_titles[]`, `target_industries[]`, `seniority_level`, `employment_type`, `emphasis_skills[]`, `exclusions[]`, `preferred_tone`, `max_bullets_per_role`, `page_limit`, `primary_export_format`, `static_prompt`, optional **baseline resume** (`baseline_original_filename`, `baseline_file_path`, `baseline_extracted_text`), `created_at`, `updated_at`

### BulletBankEntry

A single experience bullet in the master content library. Immutable during generation.

**Fields:** `bullet_id`, `company`, `job_title`, `date_range_start`, `date_range_end`, `bullet_text`, `early_career`, `import_source` (manual | excel | resume_parse), `created_at`, `updated_at`

### SkillsBankEntry

A single skill/competency in the skills library.

**Fields:** `skill_id`, `skill_name`, `category`, `created_at`, `updated_at`

### FewShotExample

A weak→strong bullet pair used in generation prompts.

**Fields:** `example_id`, `weak_bullet`, `strong_bullet`, `created_at`, `updated_at`

### ResumeTemplate

The uploaded DOCX file and its parsed structure.

**Fields:** `template_id`, `file_path`, `parsed_sections[]`, `ai_writable_sections[]`, `static_sections[]`, `declared_fonts[]`, `uploaded_at`

### Application

An independent workspace for a single job application.

**Fields:** `application_id`, `company_name`, `role_title`, `status`, `jd_text`, `extracted_jd_requirements`, `dynamic_prompt`, `use_baseline_comparison`, `baseline_comparison_snapshot`, `latest_hr_score`, `latest_ats_score`, `created_at`, `updated_at`

### ApplicationVersion

A snapshot of the resume state within an application. Created on every generation and every save.

**Fields:** `version_id`, `application_id`, `version_number`, `trigger` (generation | manual_save), `summary_text`, `selected_bullets[]`, `rewritten_bullets[]`, `competencies[]`, `role_display_modes{}`, `checker_results`, `nli_scores`, `hr_report`, `ats_score`, `created_at`

### SelectedBullet

A bullet chosen and potentially rewritten for a specific application version.

**Fields:** `selected_bullet_id`, `version_id`, `source_bullet_id`, `role_company`, `role_title`, `original_text`, `rewritten_text`, `display_mode` (expanded | condensed), `checker_status` (pass | fail | dismissed), `checker_flag_reason`, `nli_entailment_score`, `relevance_score`

### RelevanceRanking

JD relevance scores for all bank bullets, computed during generation.

**Fields:** `ranking_id`, `version_id`, `bullet_id`, `relevance_score`, `selected_by_ai`

### ExtractedJDRequirements

Structured requirements extracted from the JD during generation Phase 1.

**Fields:** `extraction_id`, `application_id`, `explicit_requirements[]`, `implicit_requirements[]`, `key_skills[]`, `seniority_signals[]`, `extracted_keywords[]`, `created_at`

### HRReport

The HR reviewer's output for an application version.

**Fields:** `report_id`, `version_id`, `overall_score`, `category_scores{}`, `gaps[]`, `recommendations[]`, `overall_recommendation`, `created_at`

---

## 6. Key Relationships

- UserProfile has one ResumeTemplate
- UserProfile has many BulletBankEntry
- UserProfile has many SkillsBankEntry
- UserProfile has many FewShotExample
- UserProfile has many Application
- Application has one ExtractedJDRequirements
- Application has many ApplicationVersion (ordered by version_number)
- ApplicationVersion has many SelectedBullet
- ApplicationVersion has many RelevanceRanking
- ApplicationVersion has one HRReport (nullable — only exists after HR review is triggered)
- SelectedBullet belongs to BulletBankEntry via `source_bullet_id`
- RelevanceRanking belongs to BulletBankEntry via `bullet_id`
- Access: single user, no multi-tenancy — all data belongs to the one user

---

## 7. Success Criteria

### Accuracy
- No AI-generated bullet contains a metric, figure, company name, or technology not present in the source bank bullet
- No competency appears in the output that is not in the Skills Bank
- No summary claim lacks traceability to at least one bank bullet or profile field
- LLM hallucination checker catches ≥ 95% of fabricated metrics in test scenarios
- NLI entailment scorer flags ≥ 90% of semantically drifted bullets (score < 0.7) in test scenarios
- Combined checker (LLM + NLI) produces fewer than 10% false negatives on the test suite

### Traceability
- Every output bullet displays its source bank bullet on hover
- Every checker flag includes a specific reason referencing the source
- Every HR reviewer gap references the specific extracted JD requirement it maps to

### Performance
- Full generation pipeline (JD extraction + generate + rank + ATS score) completes in < 60 seconds
- Checker (LLM + NLI in parallel) completes in < 30 seconds
- HR reviewer completes in < 45 seconds
- ATS keyword score updates in < 500ms during curation (no LLM call)
- NLI entailment scoring completes in < 5 seconds for 20 bullet pairs (local model)
- Editor interactions (save, improve bullet) respond in < 3 seconds (excluding LLM calls)

### Usability
- Time from pasting JD to exported resume: under 15 minutes for a returning user
- Onboarding (profile + bank import + template upload) completable in under 30 minutes

### Data Integrity
- Bullet Bank is never modified by any AI pipeline operation
- Skills Bank is never modified by any AI pipeline operation
- Every application version is preserved and retrievable

---

## 8. Edge Cases & Constraints

### JD Input
- Empty JD: Block generation; show "Please paste a job description to proceed."
- Very short JD (< 50 words): Warn "This JD may not contain enough detail for effective tailoring. Consider pasting the full posting." Allow generation if user proceeds.
- Very long JD (> 5000 words): Truncate to first 5000 words with warning. Process normally.
- Non-English JD: Process normally; generation quality may degrade. No language detection or warning in v1.

### Bullet Bank
- Empty bank: Block generation; show "Add bullets to your bank before generating a resume."
- Single bullet in bank: Allow generation; HR reviewer will flag limited content.
- Duplicate bullets (same text, different roles): Allow — user may have performed the same achievement at different companies.
- Import with all rows invalid: Reject entire import; show row-level errors; no partial import of valid rows from a fully invalid file.
- Import with some rows invalid: Import valid rows; reject invalid rows with per-row errors; show summary ("Imported 45 of 50 rows. 5 rows had errors.").
- AI-assisted resume parsing produces incorrect structure: User reviews and corrects before confirming. System does not auto-import parsed results.

### Skills Bank
- Empty skills bank: Generation proceeds but competencies section is omitted with a warning in the editor.
- AI recommends omitting all competency categories: Flag all omissions in the editor; user must explicitly confirm.

### DOCX Template
- No template uploaded: Block export; allow generation and editing. Show "Upload a DOCX template in Settings to enable export."
- Template with unsupported fonts: Reject with specific font names listed.
- Template with sections not in the data model: Pass through as-is from template.

### Generation
- LLM API unavailable: Show "AI generation is currently unavailable. You can still edit your bank and existing applications manually." No fallback to a different model automatically.
- LLM returns malformed output: Show "Generation produced an unexpected result. Please try again." Log the raw output for debugging.
- Bank too large for context window: If total bank exceeds model context limits, warn user and suggest reducing bank size. Do not silently truncate.
- JD requirements extraction returns empty: Warn "Could not extract structured requirements from this JD. Generation will proceed with reduced accuracy." Fall back to direct matching without extracted requirements.

### Checker
- All bullets pass both LLM and NLI: Show "All bullets passed verification." in green.
- LLM passes but NLI low confidence: Show yellow warning "Low confidence — review recommended." User decides.
- NLI model unavailable (not loaded, error): LLM checker runs solo. Warning: "NLI verification unavailable — LLM checker results only."
- All bullets fail: Show all flags. User must address each one before export.

### HR Reviewer
- Perfect score (100): Rare but valid. Report still displays.
- Very low score (< 30): Recommendation = "Significant gaps — review before applying."
- Reviewer recommends a bank bullet the user already dismissed: Still surfaces the recommendation.

### ATS Keyword Scoring
- JD too short for meaningful keyword extraction: Score marked as "Low confidence" with explanation.
- All keywords matched: Score = 100. No missing keywords listed.
- Keywords extracted include generic words (e.g., "team", "work"): System filters common stop words from keyword list.

### Export
- Content exceeds page limit: Warning only. AI-assisted cut suggestions available.
- DOCX injection fails on a complex template element: Offer PDF as fallback.

### Versioning
- User has 50+ versions in one application: All preserved. UI shows most recent by default.
- User reverts to an old version then edits: Creates a new version branched from the reverted state.

---

## 9. Supported Capabilities (MVP)

### AI Generation Capabilities

| Capability | Description | Example |
|-----------|-------------|---------|
| JD requirements extraction | Extract structured requirements from JD before bullet matching | JD → {explicit: ["5+ years PM", "AI/ML products"], implicit: ["cross-functional leadership"], skills: ["LLM", "NLP"]} |
| Bullet selection | Select relevant bullets from bank per role based on extracted JD requirements | JD requires "ML pipelines" → selects Bond Recommender bullet |
| Bullet rewriting | Rewrite selected bullets for tone and keyword match, preserving all metrics verbatim | Source: "Reduced requests by ~70%" → Output: "Decreased feature-related client requests by approximately 70%" — WAIT, this would fail checker. Correct: preserves "~70%" |
| Summary generation | Draft a tailored summary paragraph from bank and profile | Tailored to emphasise AI experience for an AI PM role |
| Competency filtering | Reorder and filter skills bank per JD, omit irrelevant categories | JD is non-technical → omit Toolkit category, flag for user |
| Relevance ranking | Score all bank bullets against JD relevance | Each bullet gets 0–100 score; displayed in curate panel |
| Condensed display | Auto-generate one-liner from top bullet for condensed roles | "Led Agile transformation across 4 products, shipping features in 2-week sprints." |
| Bullet improvement | Rewrite a single bullet per user instructions | User: "lead with revenue impact" → AI restructures bullet |
| Cut suggestions | Rank bullets by relevance and suggest removals when over page limit | "Remove bullet 3 from TEG role (lowest relevance: 22/100)" |

### Checker Capabilities

| Check | Layer | Description |
|-------|-------|-------------|
| Metric preservation | LLM | Every number in output exists verbatim in source |
| Claim tracing | LLM | Every responsibility/achievement traces to source |
| Entity verification | LLM | No company/product/technology invented |
| Category preservation | LLM | Rewrite preserves claim categories from source |
| Summary verification | LLM | Every summary claim backed by bank or profile |
| Competency verification | LLM | Every output skill exists in Skills Bank |
| Semantic entailment | NLI | Source entails output — quantitative confidence score |
| Drift detection | NLI | Low score flags meaning changes that preserve surface facts |

### HR Reviewer Capabilities

| Evaluation | Description |
|-----------|-------------|
| Keyword match | Skills/keywords in extracted JD requirements vs resume |
| Seniority signals | Does the resume read at the right level? |
| Gap identification | Extracted JD requirements not addressed |
| Unused bullet surfacing | Bank bullets that could close a gap |
| Fit scoring | 0–100 overall with category breakdown |

### ATS Scoring Capabilities

| Capability | Description |
|-----------|-------------|
| Keyword extraction | Extract key skills, technologies, titles from JD via NLP |
| Match scoring | Score 0–100 based on keyword presence in resume content |
| Missing keyword identification | List specific keywords not found in selected content |
| Real-time update | Score recalculates as user curates (no LLM call) |

---

## 10. API Contract

### Generate Resume

**Endpoint:** `POST /api/applications/{application_id}/generate`

**Request:**
```json
{
  "jd_text": "Full job description text...",
  "dynamic_prompt": "Optional per-application instructions..."
}
```

**Response:**
```json
{
  "version_id": "v_abc123",
  "version_number": 3,
  "extracted_jd_requirements": {
    "explicit_requirements": ["5+ years PM experience", "AI/ML product development"],
    "implicit_requirements": ["Cross-functional leadership", "Data-driven decision making"],
    "key_skills": ["LLM", "NLP", "ML pipelines", "stakeholder management"],
    "seniority_signals": ["senior", "lead", "strategy"]
  },
  "summary": "Senior Product Manager with 8+ years...",
  "selected_bullets": [
    {
      "selected_bullet_id": "sb_001",
      "source_bullet_id": "b_042",
      "role_company": "Behavox",
      "role_title": "Product Manager 3 (Senior)",
      "original_text": "Launched Mosaic Scout, an LLM-powered...",
      "rewritten_text": "Launched an LLM-powered data discovery interface...",
      "relevance_score": 92,
      "display_mode": "expanded",
      "matched_jd_requirements": ["AI/ML product development", "LLM"]
    }
  ],
  "competencies": [
    {
      "category": "Product Leadership & Strategy",
      "skills": ["Platform strategy", "Roadmapping", "Stakeholder management"],
      "omitted": false
    }
  ],
  "role_display_modes": {
    "Behavox": "expanded",
    "RealTair Inc": "condensed"
  },
  "condensed_lines": {
    "RealTair Inc": "Led Agile transformation across 4 real estate tech products, shipping features in 2-week sprints."
  },
  "relevance_rankings": [
    {
      "bullet_id": "b_042",
      "relevance_score": 92,
      "selected_by_ai": true
    }
  ],
  "ats_score": {
    "score": 78,
    "matched_keywords": ["AI", "ML", "LLM", "NLP", "stakeholder management"],
    "missing_keywords": ["team management", "UK payments"]
  }
}
```

### Run Hallucination Checker

**Endpoint:** `POST /api/applications/{application_id}/versions/{version_id}/check`

**Response:**
```json
{
  "llm_results": [
    {
      "selected_bullet_id": "sb_001",
      "status": "pass",
      "reasoning": "All metrics preserved. Claim categories intact. No added entities."
    },
    {
      "selected_bullet_id": "sb_003",
      "status": "fail",
      "reasoning": "Source states '~30%' but output claims '40%'. Metric drift detected.",
      "flag_reason": "Metric mismatch: source says '~30%', output says '40%'.",
      "rule_violated": "CHK-1"
    }
  ],
  "nli_results": [
    {
      "selected_bullet_id": "sb_001",
      "entailment_score": 0.94,
      "confidence_level": "high"
    },
    {
      "selected_bullet_id": "sb_003",
      "entailment_score": 0.42,
      "confidence_level": "likely_drift"
    }
  ],
  "combined_flags": [
    {
      "selected_bullet_id": "sb_003",
      "llm_status": "fail",
      "nli_score": 0.42,
      "severity": "high",
      "action_required": true
    }
  ],
  "summary_results": [],
  "competency_results": [],
  "overall_pass": false
}
```

### Run HR Reviewer

**Endpoint:** `POST /api/applications/{application_id}/versions/{version_id}/review`

(Same structure as before, with gaps now referencing extracted JD requirements)

### Get ATS Score

**Endpoint:** `GET /api/applications/{application_id}/versions/{version_id}/ats-score`

**Response:**
```json
{
  "score": 78,
  "matched_keywords": ["AI", "ML", "LLM", "NLP", "stakeholder management"],
  "missing_keywords": ["team management", "UK payments"],
  "keyword_locations": {
    "AI": ["summary", "Behavox bullet 1", "competencies"],
    "stakeholder management": ["competencies"]
  }
}
```

### Export Resume

**Endpoint:** `POST /api/applications/{application_id}/versions/{version_id}/export`

**Request:**
```json
{
  "format": "docx"
}
```

**Response:** Binary file download (DOCX or PDF)

---

# ━━━ ADVANCED: Applicable Sections ━━━

## 12. Data Flow Contract (Pipeline)

### 12.1 Pipeline Stages

```
JD Input → JD Requirements Extraction (LLM Phase 1) → Bullet Selection & Rewriting (LLM Phase 2) → Relevance Ranking → ATS Keyword Scoring (NLP) → User Curation → User Editing → Hallucination Check (LLM CoT + NLI in parallel) → User Flag Resolution → HR Review (LLM) → User Recommendation Review → Export (DOCX/PDF)
```

### 12.2 Data Shape at Each Boundary

| Boundary | Key data | Transformation |
|----------|----------|----------------|
| After JD Input | Raw JD text, user profile, full bullet bank, full skills bank, static prompt, dynamic prompt, few-shot examples | No transformation — all inputs assembled |
| After JD Requirements Extraction | Structured requirements: explicit, implicit, key skills, seniority signals, extracted keywords | LLM parsed JD into structured format; persisted with `source_jd_hash` |
| After Bullet Selection & Rewriting | Selected bullets with source IDs, rewritten text, summary, competencies, role display modes | LLM selected and rewrote from bank matched against extracted requirements (may be second LLM call after extraction) |
| After Relevance Ranking | All bank bullets scored 0–100 against JD | Ranking computed as part of generation |
| After ATS Keyword Scoring | ATS score 0–100, matched keywords, missing keywords | Programmatic NLP — no LLM call |
| After User Curation | User-approved bullet selection, display modes, competency overrides | User may have swapped, added, or removed AI selections |
| After User Editing | User-modified text for any bullet, summary, or competency | Text may differ from both bank source and AI output |
| After Hallucination Check | LLM pass/fail per bullet with CoT reasoning + NLI entailment scores | Two independent verification layers compared |
| After User Flag Resolution | All flags addressed (fixed or dismissed) | User has final text ready for review |
| After HR Review | Score, gaps (mapped to extracted JD requirements), recommendations | Reviewer evaluated against structured JD requirements and remaining bank |
| After Export | DOCX or PDF file | Content injected into DOCX template structure |

---

## 14. System Prompt Contract (LLM)

### 14.1 Prompt Structure — Generation

| Section | Static/Dynamic | XML Tag | Purpose |
|---------|---------------|---------|---------|
| Role definition | Static | `<role>` | "You are a resume tailoring engine..." |
| Anti-hallucination rules | Static | `<rules>` | Hard constraints on metric preservation, source tracing |
| Quality standard | Static | `<quality_standard>` | What makes a strong bullet |
| Few-shot examples | Semi-static | `<examples>` | Weak→strong bullet pairs |
| Output format | Static | `<output_format>` | JSON structure specification |
| User profile | Dynamic | `<user_profile>` | Name, targets, preferences |
| Static prompt | Semi-static | `<user_rules>` | User's standing rules |
| Skills bank | Dynamic | `<skills_bank>` | All skills with categories |
| Bullet bank | Dynamic | `<bullet_bank>` | All bank entries |
| Resume structure | Dynamic | `<resume_structure>` | Parsed DOCX sections |
| Dynamic prompt | Dynamic | `<application_instructions>` | Per-application instructions |
| Job description | Dynamic | `<job_description>` | The pasted JD text (extraction prompt); tailoring may use structured requirements only — see `generation_phase2_v1.txt` |

**Temperature:** 0.3 (tailoring); extraction uses a lower capped temperature in code.

**Implementation:** Extraction and tailoring are separate prompt files in production (`generation_extract_v1.txt`, `generation_phase2_v1.txt`). Legacy combined templates may list `<job_description>` in one document.

### 14.2 Prompt Structure — Hallucination Checker

| Section | Static/Dynamic | XML Tag | Purpose |
|---------|---------------|---------|---------|
| Role definition | Static | `<role>` | "You are a factual accuracy auditor..." |
| Checking rules | Static | `<rules>` | What to verify |
| Output format | Static | `<output_format>` | CoT reasoning + structured JSON |
| User profile | Dynamic | `<user_profile>` | For summary verification |
| Skills bank | Dynamic | `<skills_bank>` | For competency verification |
| Bullet pairs | Dynamic | `<audit_pairs>` | Source ("verified source") vs output ("candidate text") |
| Summary text | Dynamic | `<summary_to_audit>` | Summary content |
| Competencies | Dynamic | `<competencies_to_audit>` | Output competencies |

**Temperature:** 0.0 (deterministic — accuracy-critical)

### 14.3 Prompt Structure — HR Reviewer

| Section | Static/Dynamic | XML Tag | Purpose |
|---------|---------------|---------|---------|
| Role definition | Static | `<role>` | "You are a skeptical HR reviewer..." |
| Evaluation criteria | Static | `<evaluation_criteria>` | What to assess |
| Scoring rubric | Static | `<scoring_rubric>` | How to score |
| Critical tone instruction | Static | `<tone>` | "Be direct and critical." |
| Output format | Static | `<output_format>` | Structured report JSON |
| Extracted JD requirements | Dynamic | `<jd_requirements>` | Structured from Phase 1 |
| Job description | Dynamic | `<job_description>` | The JD text |
| Resume content | Dynamic | `<resume>` | The checked resume |
| Unused bullets | Dynamic | `<unused_bullets>` | Top-ranked unselected bank bullets |

**Temperature:** 0.2

### 14.4 Dynamic Injection Points

| Point | Source | When |
|-------|--------|------|
| `userProfile` | UserProfile table | Always |
| `staticPrompt` | UserProfile.static_prompt | Always |
| `dynamicPrompt` | Application input | When user provides one |
| `bulletBank` | All BulletBankEntry records | Always (generation) |
| `skillsBank` | All SkillsBankEntry records | Always (generation, checker) |
| `fewShotExamples` | All FewShotExample records | Always (generation) |
| `resumeStructure` | ResumeTemplate.parsed_sections | Always (generation) |
| `jdText` | Application.jd_text | Always |
| `extractedRequirements` | ExtractedJDRequirements | HR reviewer, ATS scoring |
| `sourceBullets` | BulletBankEntry records for selected bullets | Checker only |
| `outputBullets` | SelectedBullet.rewritten_text (user-edited) | Checker only |
| `resumeContent` | Full checked resume text | HR reviewer only |
| `unusedBullets` | RelevanceRanking where selected_by_ai = false, top N | HR reviewer only |

---

## 17. End-to-End Scenarios (Pipeline)

Detailed E2E scenarios are maintained in the separate `e2e-scenarios.md` document.

---

## 18. Assumptions

- User has API keys for Anthropic (Claude) and/or OpenAI — keys configured in Settings, not hardcoded
- User's bullet bank fits within the model's context window (up to ~200 bank bullets for Opus with full pipeline context)
- Cost per full run (Opus generation + Opus HR review + Sonnet checker) is approximately $0.40–$0.60, scaling with bank size. Consistency check doubles this.
- The user's DOCX template uses a single-column layout for experience sections with a table only in the competencies section
- Docker and Docker Compose are installed on the user's machine
- The app runs on localhost only — no network exposure, no authentication required
- Backup strategy: SQLite is a single file (`data/resumeforge.db`). User should periodically copy this file to a backup location. No automated backup in v1.
- A lightweight NLI model (~500MB) runs locally inside the Docker container for entailment scoring
- **v1 is PM-specific by default.** Few-shot examples, quality standard rules (QS-1 through QS-7), HR reviewer seniority definitions, and default competency categories are all calibrated for Product Management roles. The data model and architecture are field-agnostic — any user can override these defaults via Settings — but out-of-the-box the AI assumes PM conventions. v2 profile modes will extract these into selectable, swappable configurations per profession.

---

## Model Recommendations

| Task | Default Model | Temperature | Reason |
|------|--------------|-------------|--------|
| Resume generation | Claude Opus (latest) | 0.3 | Highest instruction-following for constrained rewrites; moderate temperature for natural rewriting |
| Hallucination checker | Claude Sonnet (latest) | 0.0 | Deterministic, accuracy-critical structured audit; validate before downgrading to Haiku |
| HR reviewer | Claude Opus (latest) | 0.2 | Requires genuine critical reasoning; low temperature for consistent evaluation |
| Bullet improvement | Claude Sonnet (latest) | 0.3 | Single-bullet rewrite; good quality/cost balance |
| Cut suggestions | Claude Sonnet (latest) | 0.2 | Ranking task with straightforward criteria |
| Resume parsing (import) | Claude Sonnet (latest) | 0.0 | Structured extraction; deterministic for consistency |

All tasks configurable per-provider (Anthropic or OpenAI) in Settings. Prompts use XML-tagged sections per Anthropic best practices. Prompts may require per-provider tuning.

---

## v2 Scope

- Template library with per-application template selection
- Cover letter generation with tone capture from user writing samples
- Job application form answering (agentic — separate workstream, do not influence v1 architecture)
- Multi-column and complex DOCX layout support
- SelfCheckGPT-style multi-sample consistency checking as a default (v1 has it as optional)
- **Profile Modes** — selectable professional personas that adapt the AI's behaviour to the user's field. Each profile mode configures: few-shot examples (weak→strong bullet pairs relevant to that field), quality standard rules (e.g., academic CVs allow passive voice; nursing resumes emphasise certifications and patient outcomes), HR reviewer evaluation criteria (what "senior" means differs by industry), seniority signal definitions, and default competency categories. Initial modes: Product Management, Software Engineering, Nursing/Healthcare, Marketing, Consulting, Academic/Research. Users select a mode during onboarding; mode is changeable in Settings. Custom modes can be created by duplicating and editing an existing one. v1 ships with Product Management defaults hardcoded — profile modes extract these into a selectable, swappable configuration layer.

## v3 Scope — Public Release

> **Reminder:** These items are required before publishing ResumeForge as a product others can use. Do not attempt v3 until v1 and v2 are stable and personally validated.

- Multi-user support with authentication (OAuth or email/password)
- Cloud hosting option (deploy to a VPS or managed service) alongside local Docker
- User data encryption at rest
- Onboarding wizard with guided walkthroughs for non-technical users
- Stripe/payment integration if offering a hosted version
- Privacy policy and terms of service
- Landing page and documentation site
- Telemetry/analytics (opt-in) for usage patterns
- Rate limiting and cost controls per user for LLM API calls
- Backup and data export (user can download all their data)
- Accessibility audit (WCAG compliance)
- Browser extension for capturing JDs from job boards (à la Teal's Chrome extension)
