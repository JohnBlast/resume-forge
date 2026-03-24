# AI/LLM Concepts for Product Managers
## A Learning Guide from the ResumeForge Project

> **Audience:** Product managers with some AI awareness but looking to deepen their technical fluency — especially around LLMs, prompt engineering, and building AI-powered products.

---

## Table of Contents

1. [The Big Picture: How LLMs Fit Into a Product](#1-the-big-picture-how-llms-fit-into-a-product)
2. [Core LLM Concepts You Need to Know](#2-core-llm-concepts-you-need-to-know)
3. [Prompt Engineering: The Product Lever You Control](#3-prompt-engineering-the-product-lever-you-control)
4. [Structured Output: Getting Machines to Speak Your Schema](#4-structured-output-getting-machines-to-speak-your-schema)
5. [Hallucination: The #1 Risk in AI Products](#5-hallucination-the-1-risk-in-ai-products)
6. [Multi-Phase Pipelines: The Real Architecture of AI Features](#6-multi-phase-pipelines-the-real-architecture-of-ai-features)
7. [Tone & Voice: Making AI Sound Human](#7-tone--voice-making-ai-sound-human)
8. [Multi-Model Architecture: When One Brain Isn't Enough](#8-multi-model-architecture-when-one-brain-isnt-enough)
9. [Agentic Patterns: Beyond Single-Shot AI](#9-agentic-patterns-beyond-single-shot-ai)
10. [Cost, Tokens, and the Economics of LLM Products](#10-cost-tokens-and-the-economics-of-llm-products)
11. [Quality Assurance for AI Features](#11-quality-assurance-for-ai-features)
12. [What ResumeForge Chose NOT to Use (and Why)](#12-what-resumeforge-chose-not-to-use-and-why)
13. [Product Decisions Shaped by Technical Constraints](#13-product-decisions-shaped-by-technical-constraints)
14. [Glossary](#14-glossary)

---

## 1. The Big Picture: How LLMs Fit Into a Product

ResumeForge is a locally-run AI **career coach** for job applications. A user pastes a job description, and the system recommends the best bullets from their experience bank, rewrites them for relevance, and generates a tailored summary. Then it checks its own work for accuracy, evaluates the result through the eyes of a skeptical hiring manager, and can generate interview Q&A answers grounded in the user's real experience — adapted to match their natural writing voice. **Primary output stays in-app** (copy from UI); optional **Google Docs export** creates a formatted document on the user's Drive after OAuth setup. There is no DOCX/PDF template export.

**The key insight:** The LLM is not the product. It's an engine inside the product. The product is the workflow — the end-to-end experience of going from "I found a job posting" to "I have a tailored, verified, high-quality resume and I'm prepared for the interview."

### Where the LLM sits in the stack

```
User Action (paste JD, ask question)
  → Frontend (React UI)
    → Backend API (FastAPI)
      → Business Logic (validation, orchestration, storage)
        → LLM Call(s) (Anthropic/OpenAI API)
          → Response Parsing & Validation
            → Post-Processing (polish, tone adaptation)
                → Quality Checks (LLM + NLI model)
                → Database Storage
                  → UI Update
                  → [Optional] Google Docs Export (assembly, no LLM)
```

**PM takeaway:** An LLM call is typically one step in a larger pipeline. Your job is to design the pipeline — what happens before, during, and after the AI call. The model is a supplier; your product is the experience.

---

## 2. Core LLM Concepts You Need to Know

### 2.1 Tokens: The Currency of LLMs

LLMs don't read words — they read **tokens**. A token is roughly ¾ of a word (so "unprecedented" is 3 tokens, "AI" is 1). Every API call has:

- **Input tokens** — what you send (your prompt + context)
- **Output tokens** — what the model generates (the response)

Both cost money. Input tokens are cheaper; output tokens are more expensive.

**In ResumeForge:** A single generation call sends ~20KB of prompt (the full bullet bank, job description, rules, examples) and receives ~8KB of structured JSON back. That's roughly 7,000 input tokens and 2,000 output tokens.

**PM takeaway:** Token count directly drives cost, latency, and quality. More context = better output but higher cost and slower response. You're constantly making trade-offs here.

### 2.2 Temperature: Creativity vs. Consistency

**Temperature** (0.0 to 1.0+) controls randomness in the model's output:

| Temperature | Behavior | Best For |
|------------|----------|----------|
| 0.0 | Nearly deterministic, same input → same output | Fact-checking, classification, auditing |
| 0.1 | Minimal variation, very predictable | Light editing, polish passes |
| 0.2–0.3 | Mostly consistent with slight variation | Content generation with guardrails |
| 0.5–0.7 | Creative, varied responses | Brainstorming, writing drafts |
| 1.0+ | Highly random, surprising | Creative writing, exploration |

**In ResumeForge** (each phase tuned independently):
- **Checker** uses 0.0 — you want identical, strict auditing every time (runs on Haiku for cost savings)
- **Polish** uses 0.1 — minimal edits, just clean up artifacts (optional via `qa_use_llm_polish`)
- **HR Reviewer** uses 0.2 — mostly deterministic evaluation
- **Generation** uses 0.3 — balanced between good writing and consistency
- **Tone adaptation** uses 0.3 — needs to match a voice but stay grounded
- **Q&A answers** use 0.35 — a bit more personality in interview prep
- **Consistency Check** re-runs generation at 0.5 to see if results change (if they do, the original recommendations may be "brittle")

**PM takeaway:** Temperature is a product decision, not just a technical setting. "How creative should this feature be?" is a question only PMs can answer. Notice how ResumeForge uses *different temperatures for different phases of the same feature* — the Q&A pipeline generates at 0.35, polishes at 0.1, and adapts tone at 0.3. Each phase has its own creativity budget.

### 2.3 Models: Choosing the Right Brain

Not all models are equal. They vary in:

| Dimension | Cheaper Models (Haiku) | Mid-Tier (Sonnet) | Premium (Opus) |
|-----------|----------------------|-------------------|----------------|
| Cost | ~$0.25/M input tokens | ~$3/M input tokens | ~$15/M input tokens |
| Speed | Fast (< 2s) | Medium (3-8s) | Slow (10-30s) |
| Reasoning | Good for simple tasks | Great for most tasks | Best for complex reasoning |
| Following rules | Adequate | Strong | Strongest |

**In ResumeForge:** Claude Sonnet is the default for generation, HR review, bullet improvement, and Q&A. **Claude Haiku** is used for the **Checker** and **Q&A classifier** — cost-saving for tasks where a lighter model suffices (strict auditing, simple classification). Users can override any task's model via Settings → Model Config.

**PM takeaway:** Model selection is a cost/quality/latency trade-off. Use cheaper models (Haiku) for deterministic or simple tasks; reserve Sonnet for complex generation. Let users override if they're willing to pay more.

### 2.4 Context Window: How Much the Model Can "See"

A model's **context window** is how many tokens it can process in one call (input + output combined). Claude Sonnet supports ~200K tokens. GPT-4o supports ~128K.

**In ResumeForge:** The **tailoring** step loads the full bullet bank, profile, rules, examples, and structured requirements in one call. When the JD changed, a separate **extraction** call runs first (JD-only prompt); when the JD hash matches a cached extraction, only tailoring runs — still one large context for that step.

**PM takeaway:** If your data fits in the context window, you can skip complex retrieval architectures. "Just put it all in the prompt" is a valid strategy for small-to-medium datasets.

---

## 3. Prompt Engineering: The Product Lever You Control

Prompt engineering is how you instruct the AI. It's the closest thing to "programming" an LLM, and it's one of the most impactful things a PM can influence.

ResumeForge has **15+ prompt templates** — each carefully engineered for a specific task (generation, extraction, checker, HR reviewer, HR reviewer baseline, bullet improvement, Q&A generator, Q&A classifier, Q&A polish, tone adapter, tone extractor, consistency check, gap verification, comparison suitability). The project demonstrates that prompt design is iterative product work, not a one-and-done engineering task.

### 3.1 Anatomy of a Well-Structured Prompt

ResumeForge's generation **templates** (extract + phase 2 + legacy combined) span multiple files — here's how the tailoring prompt is structured conceptually:

```
<role>              → Who the AI should be ("expert resume tailoring engine")
<rules>             → Hard constraints it must follow (anti-hallucination rules AH-1 to AH-7)
<quality_standard>  → What "good" looks like (15 quality standards QS-1 to QS-15)
<relevance_scoring> → Explicit scoring rubric with weights
<generation_mode>   → Behavioral switch (conservative/balanced/aggressive)
<baseline_resume>   → (Optional) When user enables "Use existing resume as reference," injects profile baseline text + BA-1–BA-8 rules so the model produces a version that's better than the baseline
<examples>          → Few-shot examples of good output
<output_format>     → Exact JSON schema expected
<user_profile>      → Context about the user
<bullet_bank>       → The data to work with (XML-formatted)
<job_description>   → The input to respond to
<task>              → Step-by-step instructions (in production: extraction and tailoring may be separate LLM calls; phase-2 prompt uses structured requirements from DB)
```

**PM takeaway:** A prompt is a product spec for an AI. The clearer and more structured your spec, the better the output. Invest in prompt design the way you'd invest in a PRD.

### 3.2 Key Prompt Engineering Techniques

#### Role-Based Framing
Each prompt starts by telling the model who it is:
- Generation: *"You are an expert resume tailoring engine"*
- Checker: *"You are a factual accuracy auditor. You are NOT helpful. You are NOT generous. Err toward flagging."*
- HR Reviewer: *"You are a skeptical, critical hiring manager"*
- Q&A Generator: *"Expert career coach and application writer"*
- Polish: *"Light formatting editor — clean up obvious AI artifacts without rewriting"*
- Tone Adapter: *"Voice ghostwriter"*

**Why it matters:** The persona shapes the model's behavior. A "helpful assistant" will be lenient. A "strict auditor" will catch more errors. A "light editor" won't over-rewrite. The role you assign is a product decision.

#### Explicit Rules with IDs
Instead of vague instructions ("be accurate"), ResumeForge uses numbered, specific rules:

> **AH-1:** Every metric must appear verbatim from the source bullet. No rounding, no approximation.
> **AH-3:** Every factual claim must trace to a single source bullet.
> **CHK-1:** Every number in the candidate text must appear exactly in the source (70% ≠ ~70%).

**Why it matters:** Numbered rules are easier for the model to follow and easier for you to test. You can say "the model violated CHK-3" and trace exactly what went wrong. ResumeForge uses this pattern across every prompt — AH rules for anti-hallucination, QS for quality standards, CHK for checking, QA-SG for structure guides, QA-HL for holistic answers, QA-WS for writing style, TA for tone adaptation.

#### Anti-Pattern Rules (What NOT to Do)
Beyond telling the model what to do, ResumeForge explicitly lists what *not* to do — with IDs:

```
ANTI-PATTERNS — do NOT do any of the following:
QA-SG-N1: Do NOT use the guide text as bold headers or section labels.
          Bad: "**Regarding the users:**", "**The problem the product addressed:**"
QA-SG-N2: Do NOT start paragraphs with reformulations of the guide text.
          Bad: "The complexity was significant because...", "My specific contribution was..."
QA-SG-N3: Do NOT follow the guide order mechanically.
QA-SG-N4: Do NOT use transitional phrases that signal you're moving to the "next guide."
          Bad: "Moving on to...", "In terms of...", "As for..."
QA-SG-N5: Do NOT produce one paragraph per guide.
```

**Why it matters:** LLMs have strong defaults. If you don't explicitly ban a behavior, it will happen. Negative examples are as important as positive ones. The "Bad:" examples give the model concrete patterns to avoid — much more effective than abstract instructions.

#### Scoring Rubrics
Rather than asking the model to "score relevance," ResumeForge provides an explicit formula:

> - 40% keyword match with JD
> - 30% semantic similarity to requirements
> - 20% seniority alignment
> - 10% recency
> - +10 bonus for quantified impact
> - -10 to -30 penalty for domain mismatch

**Why it matters:** Without a rubric, the model invents its own criteria (and they change between calls). A rubric makes scoring transparent, reproducible, and debuggable.

#### Two-Phase Task Breakdown (with Caching)
The generation prompt explicitly says:

> **PHASE 1 — EXTRACT JD REQUIREMENTS:** Parse the job description into explicit requirements, implicit requirements, key skills, seniority signals, and valued adjacent capabilities.
>
> **PHASE 2 — GENERATE TAILORED RESUME:** Using Phase 1 output, score all bullets, select top bullets, rewrite them, draft summary, filter competencies.

When the persisted JD hash matches the current job description, extraction is skipped — only the tailoring LLM runs (**warm path**), saving latency and cost. If the JD changed or there is no matching extraction, extraction runs first, then tailoring (**cold path**, two sequential LLM calls).

**Why it matters:** Complex tasks need decomposition. Telling the model "do everything at once" produces worse results than "first do X, then use X to do Y." This is called **chain-of-thought** prompting.

#### Few-Shot Examples
Users can provide "weak → strong" bullet pairs:

> **Weak:** Managed a team
> **Strong:** Led cross-functional team of 8 engineers and designers, delivering $2.4M product launch 3 weeks ahead of schedule

ResumeForge ships with 5 default examples (onboarding flows, experiment results, analytics dashboards, feature stores, security audits) and lets users add their own.

**Why it matters:** Examples teach the model your quality bar better than rules alone. This is **in-context learning** — the model adapts to your standards without retraining.

#### Separation of Concerns in Prompts

The Q&A generator prompt separates rules into distinct blocks, each with a clear responsibility:

| Block | Responsibility | Rules |
|-------|---------------|-------|
| `<rules>` | Anti-hallucination | QA-AH-1 to QA-AH-7 |
| `<synthesis_rules>` | What the model IS allowed to synthesize | QA-S-1 to QA-S-5 |
| `<holistic_answer_rules>` | Career-spanning narrative quality | QA-HL-1 to QA-HL-5 |
| `<structure_guide_rules>` | Handling multi-part questions | QA-SG-1 to QA-SG-5, QA-SG-N1 to QA-SG-N5 |
| `<gap_handling>` | Missing experience strategy | QA-G-1 to QA-G-5 |
| `<writing_style>` | Concrete over abstract, no padding | QA-WS-1 to QA-WS-3 |
| `<answer_format>` | Word counts by question type | — |

**Why it matters:** Modular prompt design lets you iterate on one concern without breaking others. If answers are too mechanical, you tweak `<structure_guide_rules>`. If they hallucinate, you tweak `<rules>`. If they're too generic, you tweak `<holistic_answer_rules>`. Each block is independently testable.

### 3.3 The Generation Mode Pattern

ResumeForge offers three modes that modify behavior within the same prompt:

| Mode | Behavior | When to Use |
|------|----------|-------------|
| Conservative | Minimal rewriting, prefer original wording | When your bullets are already strong |
| Balanced | Match JD tone and keywords, moderate rewriting | Default for most applications |
| Aggressive | Maximize JD keyword alignment, heavier rewriting | When targeting very specific roles |

**PM takeaway:** You can build configurable AI features without building separate prompts. A single well-structured prompt with conditional sections gives users control without engineering overhead.

### 3.4 The Holistic Answer Pattern

One of the most interesting prompt engineering problems: how do you stop the AI from only talking about the most recent job?

The Q&A generator has **holistic answer rules** (QA-HL-1 to QA-HL-5) that force career-spanning narratives:

> **QA-HL-1:** USE EVIDENCE FROM MULTIPLE COMPANIES. If evidence bullets come from 3 different companies, the answer should reference at least 2.
>
> **QA-HL-2:** CONNECT EXPERIENCE TO THE TARGET COMPANY. Reference what the company actually does (from the JD).
> Bad: "I'm excited about DHL because of the global reach and complexity."
> Good: "Managing cross-border compliance at Behavox maps directly to DHL's challenge of coordinating logistics regulations across 220+ countries."
>
> **QA-HL-4:** BUILD A NARRATIVE ARC across experiences. Show how they built on each other.
> Bad: "At Company A, I did X. At Company B, I did Y."
> Good: "Building ETL pipelines at Euroland IR taught me how messy real-world data is. That foundation made me effective at Behavox where the data challenges were bigger."

**PM takeaway:** LLMs are lazy summarizers — they'll grab the most prominent context and ignore the rest. If you want breadth, you have to explicitly demand it with rules, bad/good examples, and minimum diversity thresholds.

---

## 4. Structured Output: Getting Machines to Speak Your Schema

LLMs generate free-form text by nature. But products need structured data — JSON objects, arrays, specific fields. Getting reliable structured output is one of the hardest practical challenges.

### 4.1 The Problem

You ask for JSON. The model might return:
```
Here's the result:

```json
{"score": 85, "gaps": [...]}
```

Hope this helps!
```

That extra prose before and after breaks your parser.

### 4.2 ResumeForge's Three-Tier Extraction Strategy

1. **Code block extraction** — Look for ` ```json ... ``` ` markers
2. **Raw JSON parse** — Try `json.loads()` on the entire response
3. **Regex fallback** — Find the first `{...}` pattern and parse that

For array outputs (like Q&A answers), there's a parallel `extract_json_array_from_text()` that does the same three tiers but looks for `[...]` patterns.

If all three fail → return an error message to the user ("Generation produced an unexpected result. Please try again.")

### 4.3 Prompt-Level Guardrails

Every prompt includes explicit instructions:
> *"Return ONLY valid JSON matching this exact structure. No prose. No explanation."*

And provides the exact schema:
```json
{
  "summary": "string",
  "selected_bullets": [
    {
      "source_bullet_id": "string",
      "original_text": "string",
      "rewritten_text": "string",
      "relevance_score": "number (0-100)"
    }
  ],
  "confidence": {
    "data_sufficiency": "number (0-100)",
    "overall_confidence": "number (0-100)"
  }
}
```

### 4.4 Not Everything Needs JSON

Some prompts deliberately return **plain text**, not JSON:
- **Bullet Improvement** — returns a single rewritten bullet as plain text
- **Polish** — returns cleaned-up answer text
- **Tone Adaptation** — returns rewritten text in the user's voice

**PM takeaway:** Match the output format to the task. JSON is great when you need structured fields (scores, IDs, arrays). Plain text is simpler and more reliable when you just need one piece of text back. Don't over-structure.

### 4.5 Validation After Parsing

Once JSON is extracted, it's validated with **Pydantic** (a Python validation library). If the model returns a score of "high" instead of a number, validation catches it.

**PM takeaway:** Never trust raw LLM output. Always have a parsing → validation → fallback pipeline. Design your error states as carefully as your happy paths. Users need graceful degradation, not stack traces.

---

## 5. Hallucination: The #1 Risk in AI Products

**Hallucination** = the model generates plausible-sounding content that isn't true. In a resume context: inventing metrics, inflating scope, attributing achievements to the wrong role.

This is the existential risk for AI products. A user trusts your tool, submits a resume with fabricated metrics, and gets caught in an interview. Game over — for the user's credibility and your product's reputation.

### 5.1 ResumeForge's Multi-Layer Defense

#### Layer 1: Prevention (Prompt Rules)

Seven anti-hallucination rules baked into the generation prompt:

| Rule | What It Prevents |
|------|-----------------|
| AH-1: Metrics verbatim | "Grew revenue 47%" can't become "Grew revenue ~50%" |
| AH-2: No cross-bullet synthesis | Can't combine "managed 5 engineers" + "led 3 designers" into "led team of 8" |
| AH-3: Single source tracing | Every claim must come from one specific bullet |
| AH-4: Entity name preservation | "Acme Corp" can't become "a Fortune 500 company" |
| AH-5: Claim category preservation | If source mentions team size, output must too |
| AH-6: Summary traceability | Every summary sentence must cite sources |
| AH-7: No generic filler | No "proven track record" or "passionate leader" |

These same patterns appear across multiple prompts. The Q&A generator has its own set (QA-AH-1 to QA-AH-7), the bullet improver has its own (AH-1, AH-3, AH-4, AH-7), and the tone adapter has constraints (TA-1 to TA-7) that prevent fact changes during voice adaptation. **Every prompt that touches content has anti-hallucination rules.**

When the user enables "Use existing resume as reference," the generation prompt also injects **baseline awareness rules (BA-1 to BA-8)** — e.g., don't regress on requirements the baseline covers well, fix baseline weaknesses, don't copy baseline text (all content from bullet bank), preserve narrative coherence. AH rules take precedence over baseline awareness.

#### Layer 2: LLM Audit (Checker)

A separate LLM call, with a deliberately adversarial persona, compares every rewritten bullet against its source:

> *"You are a factual accuracy auditor. You are NOT helpful. NOT generous. Err toward flagging."*

The checker has its own 13 rules (CHK-1 to CHK-13) and produces a pass/fail verdict per bullet with specific reasons and severity:
- **CHK-1 to CHK-3:** Metric exactness (no rounding, combining, or averaging)
- **CHK-4 to CHK-5:** Claim traceability and scope preservation
- **CHK-6 to CHK-7:** Entity name exactness
- **CHK-8:** Category preservation (if source mentions team size, output must too)
- **CHK-9 to CHK-10:** Summary claim verification
- **CHK-11:** Competency/skills verification against skills bank

**Key design choice:** The checker is a *different* LLM call with a *different* persona. Using the same "helpful" model to check its own work produces lenient results. An adversarial persona catches more.

#### Layer 3: NLI (Natural Language Inference) Scoring

A completely different AI model — not an LLM at all — independently verifies each rewrite. **NLI** answers: "Does the rewritten text logically follow from the original?"

| NLI Score | Meaning |
|-----------|---------|
| ≥ 0.7 | Strong entailment — rewrite is well-supported |
| 0.5–0.7 | Uncertain — review recommended |
| < 0.5 | Low confidence — likely drift or hallucination |

**Why a separate model?** LLMs can be "fooled" by plausible-sounding but inaccurate text. NLI models are specifically trained on logical entailment — they're harder to fool on factual drift.

#### Layer 4: Combined Decision Matrix

| LLM Checker Says | NLI Score | Final Verdict |
|-----------------|-----------|---------------|
| FAIL | Any | Flag (HIGH severity) |
| PASS | ≥ 0.7 | Clear |
| PASS | 0.5–0.7 | Flag (MEDIUM — review recommended) |
| PASS | < 0.5 | Flag (HIGH — likely drift) |

**PM takeaway:** Hallucination prevention is not a single technique — it's a defense-in-depth strategy. Prevention (good prompts) catches most issues. Detection (checker + NLI) catches what slips through. Multiple independent validators are more reliable than one strong one. This is a pattern you can apply to any AI product where accuracy matters.

### 5.2 The Cost of Getting It Wrong

Every layer of hallucination defense adds:
- **Latency** — the checker is a full LLM call (3-8 seconds)
- **Cost** — roughly $0.10 per check
- **Complexity** — more code, more failure modes

But the cost of NOT catching a hallucination (user embarrassment, trust erosion) far exceeds the cost of prevention. This is a product judgment call: how much are you willing to invest in safety?

---

## 6. Multi-Phase Pipelines: The Real Architecture of AI Features

Most AI product demos show one prompt → one response. Real AI products look very different. ResumeForge's Q&A feature is the clearest example: it's a **six-phase pipeline** where each phase serves a distinct purpose, uses different techniques, and has different temperature settings.

### 6.1 The Q&A Pipeline: A Case Study

**Gating:** Q&A requires the HR review to be completed first — the system uses HR-identified gaps to inform gap_reframe strategies. Users see a prompt to complete HR review before Q&A unlocks.

When a user asks "Tell us about a time you contributed to improving a complex B2B product," here's what actually happens:

```
Phase 1: CLASSIFY    → What type of question is this? Are there sub-parts?
Phase 2: MAP EVIDENCE → Which bullets from the bank support this answer?
Phase 3: DECIDE STRATEGY → strong_match? partial_match? gap_reframe? decline?
Phase 4: GENERATE    → Write the answer (LLM call, temp 0.35)
Phase 5: POLISH      → Strip AI artifacts (LLM call, temp 0.1)
Phase 6: ADAPT TONE  → Rewrite in the user's voice (LLM call, temp 0.3)
```

#### Phase 1: Question Classification (Heuristic by Default, LLM Optional)

By default (`qa_use_llm_classifier: False`), the system uses **heuristic classification** — simple pattern matching. This saves cost; the LLM classifier is available as an override for uncertain cases.

| Pattern | Classification |
|---------|---------------|
| "salary", "compensation" | sensitive |
| "visa", "relocation", "availability" | logistics |
| "tell me about a time" | behavioral |
| "why do you want to", "why this company" | fit_motivation |
| "describe your experience with" | skill_validation |
| "[skill not in bank]" | gap_probing |

If the heuristic is confident, skip the LLM. If not, fall back to LLM classification.

**The structure guide problem:** Some questions have sub-parts ("Tell us about a B2B product — who were the users, what was the problem, what was your contribution, what was the outcome"). These aren't separate questions — they're *structure guides* that should produce one cohesive answer. The classifier detects these and keeps them as a single work item with guide annotations.

**PM takeaway:** Don't call the LLM when you don't need to. Heuristic classification is free and instant. Use it as a first pass, fall back to the LLM only when uncertain. This pattern — cheap filter → expensive AI — saves cost and latency at scale.

#### Phase 2: Evidence Mapping (No LLM — Algorithmic)

Before generating an answer, the system maps which bullets from the bank are relevant. This is **not** an LLM call — it's a token-overlap algorithm:

1. Tokenize the question and each bullet
2. Score overlap (keyword matching against question + JD requirements)
3. **Enforce company diversity** — max 2 bullets per company, try to cover 2+ companies
4. **Conflict detection** — flag if two bullets from the same company mention contradictory metrics
5. Use the JD-tailored rewritten text when available, fall back to original

**PM takeaway:** Evidence mapping is a great example of "don't use AI when an algorithm works." The LLM doesn't need to figure out which bullets are relevant — a simple relevance algorithm does that. The LLM's job is to *write well with the evidence it's given*. Separating "what to use" from "how to write" makes the system more reliable.

#### Phase 3: Strategy Decision (Algorithmic)

Based on evidence quality and whether the question hits a known gap (from the HR review), the system picks a strategy:

| Strategy | When | Behavior |
|----------|------|----------|
| `strong_match` | Good direct evidence, no gap | Full confident answer |
| `partial_match` | Some evidence, no gap | Answer with what's available |
| `gap_reframe` | Evidence + known gap, or just a gap | Acknowledge the gap honestly, then pivot to adjacent experience |
| `decline` | Sensitive/logistics questions | Professional deflection or brief factual response |

**Confidence scoring** (0.0–1.0): 40% evidence quality + 30% strategy strength + 30% keyword alignment. A `gap_reframe` with no evidence is capped at 0.15 confidence — the UI shows this so the user knows to review carefully.

**PM takeaway:** Strategy decisions happen *before* the LLM generates. The LLM doesn't decide "should I acknowledge this gap?" — the system decides that, and tells the LLM which approach to take. This prevents the LLM from making inconsistent strategic choices across questions.

#### Phase 4: Answer Generation (LLM Call)

The classified question, mapped evidence, strategy, and all context (user profile, bullet bank, skills, JD requirements, HR gaps) are assembled into one prompt using `qa_generator_v1.txt`.

The prompt includes word limits by question type:
- Behavioral: 150–500 words (longer if structure guides present)
- Fit/motivation: 100–350 words
- Skill validation: 100–400 words
- Gap probing: 80–150 words
- Logistics: 1–2 sentences
- Sensitive: 1–2 sentences

#### Phase 5: Polish (LLM Call — Optional)

When `qa_use_llm_polish` is enabled, a separate, lightweight LLM call removes AI artifacts from the generated text. Otherwise, polish is skipped for cost savings.

**What it removes:**
- Bold/italic markdown formatting (`**text**`, `*text*`)
- AI crutch phrases ("I am confident that", "Leveraging my expertise", "In today's fast-paced environment", "I'd be happy to share")
- Mechanical structure markers ("Moving on to...", "In terms of...", "As for...")
- Paragraph openings that echo question sub-points as headers

**What it does NOT touch:**
- Sentence structure, length, or order
- Word choices beyond the listed crutch phrases
- Natural imperfections (fragments, "And"/"But" starters, casual language)
- Any factual content, metrics, or specifics

**PM takeaway:** The polish step is a **safety net with a narrow scope**. It's deliberately constrained — "clean up artifacts, don't rewrite." This separation of concerns (generator makes content, polisher strips artifacts, tone adapter adjusts voice) prevents each step from overstepping its bounds. ResumeForge allows polish to be toggled off (`qa_use_llm_polish: False`) for cost savings when output quality is acceptable without it.

#### Phase 6: Tone Adaptation (LLM Call — Voice Matching, or Merged)

The final step rewrites the answer to match the user's natural voice — unless `qa_merge_tone_in_generation` is True, in which case tone instructions are injected into Phase 4 and a separate tone-adapt call is skipped. This is covered in detail in Section 7.

### 6.2 Why Multi-Phase Beats Single-Shot

You could build Q&A as one prompt: "Given this question and these bullets, write an answer in this tone." But:

| Single-Shot | Multi-Phase |
|------------|-------------|
| One prompt does everything | Each phase specializes |
| Hard to debug ("why is the answer bad?") | Easy to debug ("evidence was wrong" vs. "tone was off") |
| Can't skip unnecessary steps | Skip polish if no artifacts; skip tone if using default |
| Temperature is one-size-fits-all | Each phase gets its own temperature |
| Can't rerun one step | User can regenerate one answer without re-classifying all questions |

**PM takeaway:** Multi-phase pipelines are harder to build but dramatically easier to maintain, debug, and iterate on. When a feature isn't working, you need to know *which part* isn't working. A pipeline gives you that observability.

### 6.3 Single-Question Regeneration

Because the pipeline is modular, users can regenerate a single Q&A answer without re-running the entire batch. The system re-runs phases 2–6 for just that question, preserving the session's tone profile. This would be impossible if everything were a single monolithic prompt.

---

## 7. Tone & Voice: Making AI Sound Human

One of the hardest problems in AI products: the output sounds like AI. ResumeForge tackles this with a dedicated tone system.

### 7.1 The Problem

LLM-generated text has telltale patterns:
- Perfectly uniform sentence lengths
- Overly smooth transitions ("Furthermore," "Moreover," "Additionally,")
- Hedging language ("I believe," "I am confident that")
- Parallel structure in every paragraph
- No contractions, no fragments, no personality

In a job application, this is deadly. Hiring managers read hundreds of applications — they can spot AI-generated text.

### 7.2 Tone Presets

Users can choose from five tone presets:

| Preset | Avg Sentence Length | Vocabulary | Formality | Character |
|--------|-------------------|------------|-----------|-----------|
| Concise | 10 words | Simple | 0.6 | Gets to the point immediately, one idea per sentence |
| Balanced | 17.5 words | Moderate | 0.7 | Professional email to a hiring manager (default) |
| Detailed | 25 words | Moderate | 0.8 | Provides context before the point, comfortable with clauses |
| Informal | 15 words | Simple | 0.3 | Natural contractions, casual connectors ("so", "basically") |
| Formal | 22 words | Sophisticated | 0.95 | No contractions, precise vocabulary, measured tone |

Each preset is a JSON object: `{ avg_sentence_length, vocabulary_level, formality, punctuation_style, sample_markers }`.

### 7.3 Writing Sample Extraction

For users who want a more authentic voice, they can paste a writing sample (an email, a blog post, a Slack message). The system extracts a **tone profile** via LLM:

```json
{
  "avg_sentence_length": 14.2,
  "vocabulary_level": "moderate",
  "formality": 0.45,
  "punctuation_style": "sparse — mostly periods, occasional em-dashes",
  "sample_markers": [
    "starts explanations with concrete examples before generalizing",
    "uses 'basically' and 'honestly' as casual hedges",
    "breaks long ideas into multiple short sentences rather than using commas",
    "rarely uses semicolons or formal transition words"
  ]
}
```

The `sample_markers` are the key innovation — they capture **specific, actionable style observations** that the tone adapter can follow. "Uses em-dashes for asides" is more useful than "writes casually."

**PM takeaway:** Voice is hard to quantify. Numbers (sentence length, formality score) capture gross characteristics, but the specific markers capture the personality. This is a pattern: use structured data for the measurable stuff, free-text observations for the nuanced stuff.

### 7.4 Voice Ghostwriting (Tone Adaptation)

The tone adapter prompt (`tone_adapt_v1.txt`) is one of the most sophisticated prompts in the system. It's framed as a "voice ghostwriter" — not a rewriter, but someone who inhabits the user's voice.

**What it CAN do:**
- Restructure sentences
- Split or merge paragraphs
- Reorder clauses
- Add or remove filler words
- Change formality level
- Adjust contractions

**What it CANNOT do (TA-1 to TA-7):**
- Change any facts, metrics, or entity names
- Add new claims not in the source
- Remove factual content
- Change the meaning of any sentence

### 7.5 Anti-AI Detection Patterns

The tone adapter includes six explicit anti-AI patterns:

| Pattern | What It Catches | What It Does Instead |
|---------|----------------|---------------------|
| Sentence length variation | AI writes uniform 15-20 word sentences | Mix short (5-8 words) with long (25+), matching the user's pattern |
| Structural uniformity | AI uses identical paragraph shapes | Vary paragraph lengths and structures |
| Perfect transitions | "Furthermore," "Moreover," "Additionally" | Natural transitions, or just start a new thought |
| Over-hedging | "I believe," "I am confident that" | Assert or hedge naturally, matching user's pattern |
| Sophisticated vocabulary | "Utilize," "leverage," "facilitate" | Simpler words: "use," "help," "make work" |
| Compound sentence uniformity | Every sentence has the same structure | Break some compounds, merge some simples |

**PM takeaway:** "Making AI sound human" is a feature, not a bug fix. It requires dedicated engineering — you can't just add "write naturally" to a prompt. ResumeForge treats voice as a **separate pipeline phase** with its own prompt, rules, and anti-patterns. If voice quality matters to your product, invest in it as a first-class feature.

---

## 8. Multi-Model Architecture: When One Brain Isn't Enough

ResumeForge uses multiple AI models for different purposes:

| Model | Type | Purpose |
|-------|------|---------|
| Claude Sonnet (or GPT-4o) | Large Language Model | Generation, checking, reviewing, Q&A, tone |
| cross-encoder/nli-deberta-v3-base | NLI model (HuggingFace) | Entailment verification |
| spaCy en_core_web_sm | NLP model | Named entity recognition, keyword extraction |
| sklearn TF-IDF | Statistical model | Term frequency analysis for ATS scoring |

### 8.1 Why Not Use the LLM for Everything?

You could ask the LLM to extract keywords and score ATS matches. But:

- **spaCy + TF-IDF** is free, instant, and deterministic. The LLM costs money and takes seconds.
- **NLI model** is specifically trained on logical entailment. The LLM is a generalist — it's good at many things but not specialized.
- **Deterministic tools** give the same answer every time. LLMs introduce variance.
- **Token-overlap matching** for evidence mapping is trivial computation. Using an LLM to decide "which bullets are relevant" would cost 10× more and be slower.

### 8.2 Provider Abstraction

ResumeForge supports both Anthropic (Claude) and OpenAI (GPT-4o) through a **provider abstraction layer**:

```
LLMProvider (interface)
  ├── AnthropicProvider (Claude models)
  └── OpenAIProvider (GPT models)
```

Both implement the same `complete()` method. The business logic doesn't know or care which provider is being used.

**PM takeaway:** Build for model portability from day one. The AI landscape changes fast — new models, new pricing, new capabilities. An abstraction layer lets you switch models without rewriting your product.

### 8.3 Per-Task Model Configuration

Each feature can use a different model, temperature, and token budget:

| Feature | Default Model | Temperature | Max Tokens | Why |
|---------|--------------|-------------|------------|-----|
| Generation | Sonnet | 0.3 | 8,192 | Needs strong rule-following + large output |
| Checker | **Haiku** | 0.0 | 8,192 | Deterministic auditing; cost savings |
| HR Reviewer | Sonnet | 0.2 | 8,192 | Mostly deterministic evaluation |
| Bullet Improvement | Sonnet | 0.3 | 2,048 | Simple rewriting task |
| Q&A Generation | Sonnet | 0.35 | 8,192 | Needs personality + grounding |
| Q&A Classifier | **Haiku** | 0.0 | 2,048 | Simple classification; optional (heuristic default) |
| Gap Verification | Haiku | — | — | Binary classification |
| Tone Extractor | Haiku | — | — | Extract voice profile from writing sample |

*(Resume Parse is in config but not wired — bullet import uses Excel/CSV parsing only.)*

Users can override any of these via Settings → Model Config. Want Opus for generation but Haiku for checking? Go ahead.

**PM takeaway:** Not every feature needs the same model. A simple rewrite task doesn't justify a premium model. Match model capability to task complexity, and give power users the option to upgrade.

---

## 9. Agentic Patterns: Beyond Single-Shot AI

"Agentic AI" is one of the most hyped terms in AI right now. Let's demystify it.

### 9.1 What "Agentic" Actually Means

An **AI agent** is a system that:
1. **Receives a goal** (not just a single instruction)
2. **Plans** a sequence of steps
3. **Executes** steps, potentially using tools
4. **Observes** results
5. **Adapts** its plan based on observations
6. **Loops** until the goal is achieved

The key differences from simple LLM calls:

| Simple LLM Call | Agentic System |
|----------------|----------------|
| One prompt → one response | Multiple steps, potentially many LLM calls |
| No state between calls | Maintains state across steps |
| No tool use | Can call APIs, databases, search engines |
| No self-correction | Can evaluate its own output and retry |
| Human decides next step | System decides next step |

### 9.2 Where ResumeForge Sits on the Agentic Spectrum

ResumeForge is **not fully agentic** — and that's a deliberate product choice. Here's where it uses agentic patterns and where it doesn't:

#### Agentic Patterns Used

**Multi-phase pipelines with branching logic:**
The Q&A pipeline (Section 6) is the most agentic feature — it classifies, maps evidence, decides strategy, generates, polishes, and adapts tone. The strategy decision phase makes different choices based on evidence quality, creating branching execution paths.

**Parallel independent evaluation:**
The Checker runs an LLM audit and NLI scoring simultaneously (`asyncio.gather()`). Two independent "agents" evaluate the same work, and their results are merged via a decision matrix.

**Human-in-the-loop iteration:**
The HR Reviewer identifies gaps → suggests unused bullets from the bank that could close those gaps → user decides whether to add them → new version created. This is a feedback loop where AI proposes and human decides.

**Self-evaluation:**
The Consistency Check re-runs generation with different parameters to test if results are stable. This is the system evaluating its own robustness.

**Gap-aware generation:**
The Q&A generator receives HR review gaps as input. If the HR reviewer identified "no cloud experience" as a gap, and the user is asked about cloud experience, the system automatically uses a `gap_reframe` strategy. One AI's output informs another AI's behavior.

#### Agentic Patterns NOT Used

**Tool use / function calling:**
The model never calls external tools (databases, APIs, search). All context is provided in the prompt.

**Autonomous multi-step execution:**
The system doesn't loop until a goal is met. Each feature is a defined pipeline with deterministic post-processing.

**Self-correction loops:**
If generation produces bad JSON, the system doesn't retry with a better prompt. It returns an error and asks the user to try again.

### 9.3 Why Not Go Full Agent?

| Concern | Impact |
|---------|--------|
| **Predictability** | Agents can take unexpected paths. In a resume tool, predictability matters. |
| **Cost** | Each loop iteration costs money. An agent that takes 5 steps costs 5× one call. |
| **Latency** | Users waiting 30+ seconds for an agent loop is poor UX. |
| **Debugging** | "The agent did 7 steps and produced a wrong result" is harder to debug than "this one prompt produced a wrong result." |
| **Trust** | Users need to understand and control what the AI does to their resume. Black-box agents erode trust. |

**PM takeaway:** "Agentic" is a spectrum, not a binary. Use agentic patterns where they add value (parallel evaluation, human-in-the-loop iteration, gap-aware strategy) and avoid them where they add risk (autonomous loops, unpredictable tool use). The right question isn't "should we be agentic?" — it's "which agentic patterns serve our users?"

### 9.4 The Concurrency Pattern

ResumeForge limits concurrent generations to 5 (tracked in both backend semaphore and frontend Zustand store, persisted to sessionStorage). Operations (check, review) are tracked with timestamps and considered stale after 5 minutes.

**PM takeaway:** AI features need concurrency controls. Unlike traditional API calls (milliseconds, cheap), LLM calls are slow and expensive. Always design for: "What happens if 100 users click Generate at the same time?"

---

## 10. Cost, Tokens, and the Economics of LLM Products

### 10.1 Cost Per Session

A typical ResumeForge session (generate + check + review):

| Step | Input Tokens | Output Tokens | Est. Cost |
|------|-------------|---------------|-----------|
| Generation | ~7,000 | ~2,000 | ~$0.20–0.30 (Sonnet) |
| Checker | ~3,500 | ~1,000 | ~$0.02 (Haiku) |
| HR Review | ~3,500 | ~1,000 | ~$0.10 (Sonnet) |
| **Total** | **~14,000** | **~4,000** | **~$0.32–0.42** |

A Q&A session with 5 questions adds:

| Step | Est. Cost |
|------|-----------|
| Classification (heuristic default; LLM if `qa_use_llm_classifier`) | $0 or ~$0.05 |
| Generation (1 call for batch) | ~$0.20 |
| Polish (if `qa_use_llm_polish`; 1 call per answer × 5) | ~$0.10 or $0 |
| Tone adaptation (1 call per answer × 5, unless merged into generation) | ~$0.15 |
| **Q&A Total** | **~$0.35–0.50** |

Full session with Q&A: **~$0.70–0.95**. If a user iterates 3 times: ~$2.00–2.80 per application.

### 10.2 Cost Levers

| Lever | Trade-off |
|-------|-----------|
| **Model tier** | Cheaper model = lower quality. Sonnet vs Opus is 5× cost difference. |
| **Prompt length** | Shorter prompts = less context = potentially worse output |
| **Output budget (max_tokens)** | Lower budget = truncated responses. Too low and JSON gets cut off. |
| **Temperature** | No direct cost impact, but higher temp may need more retries |
| **Caching** | Reuse unchanged prompt prefixes to reduce input token costs. ResumeForge skips the extraction LLM when the stored `source_jd_hash` matches the current JD — only the tailoring call runs. |
| **Heuristic pre-filtering** | Classify questions heuristically before calling LLM → skip LLM when confident (`qa_use_llm_classifier: False` default) |
| **Algorithmic evidence mapping** | Map evidence with token overlap instead of asking the LLM → free |
| **Skip unnecessary phases** | No polish needed if output is clean (`qa_use_llm_polish: False`); merge tone into generation (`qa_merge_tone_in_generation: True`) to skip separate tone-adapt calls |

### 10.3 The Prompt Caching Opportunity

Claude offers **prompt caching**: if the first N tokens of your prompt are identical across calls, you pay a reduced rate for those cached tokens. In ResumeForge, the rules section (~5KB) is identical across all users — a prime caching candidate.

**PM takeaway:** Prompt caching is low-hanging fruit for cost reduction. If your prompts have a large static portion (system instructions, rules) and a small dynamic portion (user data), caching can cut costs 50-80% on the static part.

### 10.4 Token Budget as a Product Decision

ResumeForge sets different `max_tokens` per feature:
- Generation: 8,192 (needs room for full resume JSON)
- Q&A: 8,192 (batch of answers)
- HR Review: 8,192 (detailed but bounded)
- Resume Parse: 4,096 (structured extraction)
- Bullet Improvement: 2,048 (just one rewritten bullet)

Setting `max_tokens` too low → output gets truncated mid-JSON → parse failure → error.
Setting it too high → you're reserving capacity you don't use (and some APIs charge for reserved capacity).

**PM takeaway:** Token budgets should match expected output size. Audit your actual token usage and right-size your budgets. Over-provisioning wastes money; under-provisioning breaks features.

---

## 11. Quality Assurance for AI Features

Traditional software testing: "Does the function return the correct value?" AI testing: "Does the model return a *good enough* value... most of the time?"

### 11.1 The Evaluation Stack

ResumeForge uses six layers of quality control:

| Layer | Type | What It Catches | Cost |
|-------|------|----------------|------|
| **Prompt rules** | Prevention | Common LLM mistakes (hallucination, fluff, wrong format) | Free (part of prompt) |
| **Hallucination Checker** | Detection (LLM) | Fabricated metrics, inflated claims, unsupported statements | ~$0.10/call |
| **NLI Scoring** | Detection (ML) | Semantic drift the LLM missed | Free (local model) |
| **HR Reviewer** | Evaluation (LLM) | Poor JD fit, gaps, weak positioning | ~$0.10/call |
| **ATS Scorer** | Evaluation (deterministic) | Missing keywords, low ATS match | Free (local, spaCy) |
| **Polish step** | Cleanup (LLM) | AI artifacts, crutch phrases, mechanical structure | ~$0.02/call |

### 11.2 Deterministic vs. Probabilistic Testing

| Traditional Testing | AI Testing |
|-------------------|------------|
| Expected output is known | Expected output varies |
| Pass/fail is binary | Quality is a spectrum |
| Same input → same output | Same input → different outputs |
| Test once, trust forever | Must monitor continuously |

**ResumeForge's approach:**
- **Regression fingerprinting** — snapshot data state before/after changes to catch unintended side effects
- **Consistency checking** — re-run at higher temperature to test result stability
- **E2E tests** — full API flow tests (generate → check → review)
- **Anti-pattern regex tests** — automated checks that generated answers don't contain bold headers echoing structure guides, or start with guide-reformulation openers

### 11.3 Confidence Scores: Two Different Patterns

**Resume generation confidence** (LLM-generated):
```json
{
  "data_sufficiency": 72,
  "jd_clarity": 85,
  "overall_confidence": 76
}
```
This is generated *by the LLM* as part of the generation output. It's the model's self-assessment: "How well do the available bullets cover this job description?"

**Q&A answer confidence** (algorithmically computed):
```
confidence = 0.4 × evidence_quality + 0.3 × strategy_score + 0.3 × keyword_alignment
```
This is computed *by the system* based on evidence mapping results. It's objective: "How much supporting evidence exists for this answer?"

**PM takeaway:** Confidence scores can come from the AI (subjective self-assessment) or from your system (objective measurement). Both are useful. Algorithmic confidence is more reliable; LLM confidence captures nuances the algorithm might miss. ResumeForge uses both in different contexts.

### 11.4 The Dealbreaker Pattern

The HR Reviewer doesn't just score — it detects **dealbreakers**:

> If a critical "must-have" requirement (e.g., "5+ years Python experience") is completely unaddressed in the resume, flag it as a dealbreaker with a heavy score penalty (-15 to -25 points).

This forces the recommendation down to "significant_gaps" regardless of how good the rest of the resume is.

**PM takeaway:** AI evaluation features should distinguish severity levels. A flat score (72/100) is less useful than a score with context ("72/100, but there's a dealbreaker: no cloud experience mentioned for a cloud-native role").

### 11.5 The Bullet Preservation Threshold

A subtle but important quality pattern: if a bullet's relevance score is above a configurable threshold, ResumeForge *doesn't rewrite it at all* — it only adds bold highlighting on key phrases.

**Why:** High-relevance bullets are already well-aligned with the JD. Rewriting risks introducing errors for marginal improvement. The system says: "This bullet is already good enough — don't touch the content."

**PM takeaway:** "Less AI" is sometimes the right answer. Not every piece of content needs to be rewritten. Knowing when to leave things alone is as important as knowing when to generate.

---

## 12. What ResumeForge Chose NOT to Use (and Why)

Understanding what's absent is as instructive as understanding what's present.

### 12.1 RAG (Retrieval-Augmented Generation)

**What it is:** Store documents as embeddings in a vector database. When the user asks a question, find the most relevant documents and include them in the prompt.

**Why ResumeForge doesn't use it:** The bullet bank is small (typically <100 entries). The entire bank fits in one prompt (~15-20KB, well within context limits). RAG adds complexity (embedding pipeline, vector DB, retrieval tuning) without benefit at this scale.

**When you'd need it:** If the bullet bank grew to thousands of entries, or if users had multiple documents (cover letters, portfolios, performance reviews) that couldn't all fit in one prompt.

**PM takeaway:** RAG is powerful but not always necessary. If your data fits in the context window, "just put it all in the prompt" is simpler and often more accurate (no retrieval errors). Don't add RAG because it's trendy — add it when your data exceeds context limits.

### 12.2 Fine-Tuning

**What it is:** Training a custom version of a model on your specific data, so it learns your patterns without needing detailed prompts.

**Why ResumeForge doesn't use it:** Prompt engineering with few-shot examples achieves good-enough quality. Fine-tuning requires training data, compute resources, ongoing maintenance, and locks you to one model.

**When you'd need it:** If you had thousands of "good resume" examples and wanted the model to internalize a specific style without long prompts. Or if prompt token costs were prohibitive.

**PM takeaway:** Fine-tuning is a last resort, not a first option. Start with prompt engineering. Add few-shot examples. Only fine-tune when prompts can't achieve your quality bar or when you need to reduce prompt size for cost/latency reasons.

### 12.3 Embeddings & Semantic Search

**What it is:** Convert text to numerical vectors that capture meaning. Similar texts have similar vectors. Use this for search, clustering, or recommendation.

**Why ResumeForge doesn't use it:** The LLM handles relevance scoring directly in the prompt (with an explicit rubric). For <100 bullets, the LLM can evaluate all of them in one pass. Evidence mapping for Q&A uses simple token overlap — good enough for the scale.

**When you'd need it:** If you were building a feature like "find similar bullets across all users" or "cluster job descriptions by industry."

### 12.4 DOCX/PDF Template Export

**What it is:** User uploads a Word/PDF template; the system fills it with tailored content and exports.

**Why ResumeForge doesn't use it:** The product pivoted to a **career coach** model. Primary output is in-app (copy from UI). **Optional Google Docs export** exists — after OAuth setup, "Write resume to Google Docs" creates a formatted document on the user's Drive. Assembly is from version data (no LLM). No DOCX/PDF template upload in-app.

**When you'd use it:** When users need strict control over formatting or must submit in a specific corporate template.

### 12.5 Streaming

**What it is:** Instead of waiting for the full response, display tokens as they're generated (like ChatGPT's typing effect).

**Why ResumeForge doesn't use it:** The output is structured JSON or text that goes through post-processing (polish, tone adaptation). You can't render half a JSON object, and you can't polish an incomplete answer. The UI waits for the complete pipeline to finish.

**When you'd use it:** Chat interfaces, long-form content generation, or any feature where partial results are useful and don't require post-processing.

**PM takeaway:** Streaming is great for chat UX but doesn't help when you need complete structured output or multi-phase post-processing. Match the interaction pattern to the output type.

### 12.6 Function Calling / Tool Use

**What it is:** The LLM can call external functions (search a database, check an API, run code) as part of generating its response. The model decides *when* and *which* tools to use.

**Why ResumeForge doesn't use it:** All context the model needs is provided in the prompt. The evidence mapping, strategy decisions, and data lookups happen in application code, not via LLM tool calls. This keeps the system predictable — the LLM writes content, the application makes decisions.

**When you'd use it:** When the model needs to dynamically fetch information it can't predict in advance (web search, database queries, real-time data).

**PM takeaway:** Tool use makes the LLM more capable but less predictable. ResumeForge deliberately keeps the LLM in a "content generation" role and handles all orchestration in deterministic code. This is a common pattern in production AI systems.

---

## 13. Product Decisions Shaped by Technical Constraints

### 13.1 "Generate" is a Single Button, Not a Conversation

The user clicks one button and gets a full tailored resume. The UX is not a chat, but the backend may run **one or two** LLM calls per generate: extraction (if needed) plus tailoring — or tailoring alone when requirements are already cached for the same JD.

**Technical reason:** Separating extraction from tailoring keeps responsibilities clear; skipping extraction when the JD hash matches avoids redundant work. The model still receives full banks and structured requirements in the tailoring step — not a multi-turn chat, which would compound errors differently.

**Product implication:** The UX is "configure → generate → review" rather than "chat with AI about your resume." This is faster, more predictable, and easier to quality-check.

### 13.2 Human-in-the-Loop is Non-Negotiable

The system never directly exports a resume. Every AI output goes through a human review step. The checker flags issues. The HR reviewer suggests improvements. The user makes final edits.

**Technical reason:** No hallucination prevention is 100% effective. The combined checker + NLI catches most issues but not all.

**Product implication:** The AI is positioned as a "recommendation engine" not an "autopilot." This manages user expectations and maintains trust.

### 13.3 Local-First Architecture

All data stays on the user's machine (SQLite database). LLM calls go to the API, but the resume content is only in the prompt — not stored on Anthropic/OpenAI servers.

**Technical reason:** Resume data is highly personal. Cloud storage raises privacy and compliance concerns.

**Product implication:** Users trust the tool with sensitive career data. The trade-off is no collaboration features (single user only).

### 13.4 Conservative Defaults, Power User Overrides

Default temperature, model, and generation mode are conservative. But everything is configurable per task.

**Technical reason:** Conservative settings produce more predictable, less hallucination-prone output. Power users who understand the trade-offs can push toward more aggressive settings.

**Product implication:** New users get a safe experience. Experienced users get full control. This is a common pattern in AI products.

### 13.5 Early Career Roles Get Special Treatment

The system auto-injects condensed bullets for early career roles that the LLM might skip (because they're low-relevance to the target JD). This ensures employment continuity on the resume.

**Technical reason:** LLMs optimize for relevance. If told "select the best bullets," they'll drop low-relevance early career roles entirely — creating resume gaps that look suspicious to hiring managers.

**Product implication:** The system overrides pure AI optimization with domain knowledge. "Resume gaps look bad" is a hiring domain rule that the AI doesn't inherently understand. The product encodes it as a post-processing step.

### 13.6 Content and Voice Are Separate Concerns

The Q&A pipeline generates content first, then adapts voice last. They never happen in the same LLM call — unless `qa_merge_tone_in_generation` is enabled, which injects tone instructions into the generator for cost savings (fewer calls).

**Technical reason:** Asking a model to simultaneously write accurate content AND match a specific voice produces worse results at both. The model makes trade-offs — sometimes sacrificing accuracy for style, or vice versa.

**Product implication:** Users get accurate content in their natural voice, instead of choosing between the two. This separation also means you can change the tone adaptation system without risking content quality.

### 13.7 Baseline vs Tailored Comparison

When the user uploads a **global baseline resume** (PDF/DOCX) and enables "Use existing resume as reference" per application, the generation prompt injects the baseline text plus BA-1–BA-8 rules. The model produces a tailored version that should be *better* than the baseline for the target JD.

After generation, an **automatic baseline comparison** runs (ATS scoring, JD requirement coverage, optional suitability LLM). The verdict recommends `use_tailored` | `use_baseline` | `close_call`. HR review is separate — user manually runs it on the HR Fit tab.

**Technical reason:** Comparing baseline vs tailored with objective metrics (ATS, keyword coverage) helps users decide which resume to submit. Encoding baseline awareness in generation prevents regressions.

**Product implication:** Users with an existing "master" resume can see whether tailoring actually improves their odds, or when their baseline is already strong enough.

### 13.8 Export: Google Docs Only (Optional)

ResumeForge does not offer DOCX/PDF export in-app. Optional **Google Docs export** requires OAuth setup; "Write resume to Google Docs" assembles the version into a formatted Google Doc. No LLM is used for assembly.

**Technical reason:** DOCX/PDF template parsing adds complexity; Google Docs API provides a simpler path for users who want a shareable document.

**Product implication:** Export is opt-in. Primary workflow is copy-from-UI. Users who need a document file can use Google Docs or print-to-PDF from the in-app preview.

---

## 14. Glossary

| Term | Definition | ResumeForge Example |
|------|-----------|-------------------|
| **Token** | The unit LLMs process (~¾ of a word). Determines cost and context limits. | Generation uses ~9,000 tokens per call |
| **Temperature** | Controls output randomness (0 = deterministic, 1 = creative) | Checker uses 0.0; generation uses 0.3; polish uses 0.1 |
| **Context window** | Maximum tokens a model can process in one call | Claude Sonnet: ~200K tokens |
| **Prompt engineering** | Designing instructions to get desired LLM behavior | 11 prompt templates with rules, rubrics, anti-patterns |
| **Few-shot learning** | Teaching a model via examples in the prompt (no training required) | 5 default weak → strong bullet pairs + user additions |
| **Hallucination** | Model generates plausible but false content | Inflating "47% growth" to "~50% growth" |
| **NLI (Natural Language Inference)** | ML task: does text A logically entail text B? | Cross-encoder verifies rewrite fidelity |
| **Structured output** | Getting an LLM to return parseable data (JSON, XML) | Three-tier extraction + Pydantic validation |
| **RAG (Retrieval-Augmented Generation)** | Fetching relevant documents to include in the prompt | Not used — full bullet bank fits in context |
| **Fine-tuning** | Training a custom model version on your data | Not used — prompt engineering suffices |
| **Embeddings** | Numerical vector representations of text meaning | Not used — LLM handles relevance directly |
| **Agentic** | AI system that plans, executes, and adapts autonomously | Partial — multi-phase pipelines, gap-aware strategy, parallel eval |
| **Provider abstraction** | Interface that lets you swap AI providers without changing business logic | Anthropic ↔ OpenAI swap via factory pattern |
| **Prompt caching** | Reusing unchanged prompt prefixes to reduce cost | JD extraction cached (`cache_jd_requirements`); Claude prompt caching not yet used |
| **max_tokens** | Token budget for the model's response | Generation: 8,192; Bullet improvement: 2,048 |
| **Chain-of-thought** | Prompting the model to reason step-by-step | Two-phase generation (extract → generate) |
| **Pydantic** | Python validation library for structured data | Validates all LLM JSON responses |
| **Semaphore** | Concurrency control limiting parallel operations | Max 5 concurrent generations |
| **TF-IDF** | Statistical measure of term importance in a document | ATS keyword extraction from job descriptions |
| **spaCy** | NLP library for entity recognition, tokenization | Extracts named entities from JDs for ATS scoring |
| **Cross-encoder** | ML model that scores the relationship between two texts | NLI entailment scoring for hallucination detection |
| **Deterministic** | Same input always produces same output | ATS scorer, NLI scorer (vs. LLM calls which vary) |
| **Multi-phase pipeline** | Feature built as a sequence of specialized steps | Q&A: classify → evidence → strategy → generate → polish → tone |
| **Tone profile** | Structured description of a writing voice | `{ avg_sentence_length, vocabulary_level, formality, sample_markers }` |
| **Anti-pattern rules** | Explicit instructions of what the model must NOT do | QA-SG-N1 to QA-SG-N5: no bold headers, no guide echoing |
| **Evidence mapping** | Algorithmic (non-LLM) selection of supporting data for a prompt | Token-overlap matching of questions to bullets |
| **Strategy decision** | Pre-generation choice of approach based on available evidence | strong_match / partial_match / gap_reframe / decline |
| **Function calling / tool use** | LLM can invoke external functions during generation | Not used — orchestration is in application code |
| **Confidence score** | Numerical measure of how reliable an AI output is | Q&A: 0.4 × evidence + 0.3 × strategy + 0.3 × alignment |
| **Dealbreaker detection** | Identifying critical unfulfilled requirements | HR reviewer flags "must-have" gaps with -15 to -25 penalty |
| **Bullet preservation** | Skipping rewriting for already-strong content | Relevance ≥ threshold → keep original, add bold only |
| **Voice ghostwriting** | Rewriting text to match a specific person's writing style | Tone adapter with anti-AI detection patterns |
| **Baseline awareness (BA rules)** | Instructing the model to produce output better than a reference document | BA-1–BA-8 when "Use existing resume as reference" enabled |
| **Baseline comparison** | ATS + JD coverage comparison of baseline vs tailored resume | Verdict: use_tailored \| use_baseline \| close_call; no HR in automatic flow |
| **Google Docs export** | Optional OAuth; assemble version into formatted Google Doc | No LLM; `POST .../export-to-docs` |
| **qa_merge_tone_in_generation** | Inject tone instructions into Q&A generator to skip separate tone-adapt calls | Cost savings; fewer LLM calls |

---

*This document was generated from analysis of the ResumeForge codebase to serve as a practical learning reference for product managers working with AI/LLM-powered products.*
