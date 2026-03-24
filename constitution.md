# ResumeForge — Constitution

## Purpose

ResumeForge — Governing principles for all specification, planning, and implementation. A locally-run AI-powered resume builder that maintains a verified content bank and uses a multi-stage AI pipeline to generate tailored, hallucination-guarded resumes from job descriptions. The user is always the final authority on what goes into their resume.

---

## Principles

### 1. User as Final Authority

- Target user is a single job hunter running the app locally. Technically capable enough to edit prompts and manage structured data, but the UI should never require that capability — sensible defaults for everything.
- The user reviews and approves every AI output before it affects their resume. Nothing is auto-applied. Generation, checking, reviewing, and editing are all discrete steps the user moves through deliberately.
- Errors are specific and actionable: "Row 14: missing Date Range" not "Import failed." Warnings explain what's wrong, why it matters, and what to do about it. Ambiguous states are surfaced, never silently resolved.

### 2. Source of Truth is Sacred

- The Bullet Bank and Skills Bank are the only content sources. No AI output may contain claims, metrics, skills, or company names that do not trace to a verified bank entry.
- The banks are immutable during generation and editing. AI tailoring happens at the application level only — the banks are never modified by the AI pipeline.
- Validation is strict at data entry. Excel imports are rejected with per-row errors on missing required fields. Bullets exceeding character limits trigger warnings. The system prefers a rejected import over a corrupted bank.

### 3. Specification-First Development

- Requirements drive implementation. Every feature, edge case, and AI behaviour is documented in specs before code is written.
- Edge cases have explicit expected behaviour — never "handle gracefully." If the spec doesn't define it, the agent asks rather than guessing.
- Prompt specifications are treated as product artefacts with the same rigour as code: versioned, reviewed, and tested against acceptance scenarios. Prompts use XML-tagged sections for structure clarity per Anthropic best practices.

### 4. Incremental Delivery with Clear Boundaries

- MVP scope is explicit. Out-of-scope items are documented in a v2 section, not silently deferred or partially implemented.
- Success criteria are testable: every functional requirement can be verified with concrete inputs and expected outputs.
- v2 features (cover letters, template library, agentic form-filling) must not influence v1 architecture. Build v1 as if v2 doesn't exist, but don't make decisions that block v2.

### 5. AI-Assisted, Human-Controlled, Accuracy-First

- AI suggests; the user decides. Every AI action — bullet selection, rewriting, competency filtering, summary drafting, HR scoring — produces a recommendation the user explicitly accepts, modifies, or rejects.
- Accuracy over speed. The hallucination checker errs toward false positives. A flagged-but-correct bullet costs the user 5 seconds to dismiss. A missed hallucination costs them credibility with an employer.
- Defence in depth for accuracy: prompt-level constraints prevent hallucination at generation, a dedicated LLM checker audits output against source with chain-of-thought reasoning, a lightweight NLI model provides fast programmatic entailment scoring, and the user provides final review. No single layer is trusted alone.
- Every AI-generated bullet cites its source bank bullet. Every competency traces to the skills bank. Every summary claim maps to a bank entry. If a trace cannot be established, the content is flagged — not silently included.
- When the AI is unavailable (API down, rate-limited), the app remains functional for manual editing, bank management, and export. AI features degrade to unavailable states with clear messaging, never to fallback AI behaviour.

---

## Governance

When in doubt:

1. Refer to the feature spec and its constraints
2. Protect the user's credibility — never risk a hallucinated claim reaching an employer
3. Preserve bank integrity — reject or warn rather than silently clean or modify source data
4. Document decisions in specs, not only in code
5. When the spec is silent, ask — don't guess
