# Application Q&A Generator — Complete Implementation Plan

## Overview

Add an **Application Q&A Generator** module to ResumeForge that allows users to paste job application questions and receive high-quality, tailored answers grounded in their experience.

This module runs AFTER resume generation + HR review, consuming their outputs. It must be implemented in full — all features described below are in scope.

---

## SECTION 1 — SYSTEM ARCHITECTURE

### Module Definition

**New module:** `qa_generator` — generates grounded, tone-adapted answers to job application questions using the bullet bank as source of truth.

**Pipeline position:**

```
User pastes JD
    ↓
[1] Resume Generation  →  ApplicationVersion (selected_bullets, summary, competencies)
                           ExtractedJDRequirements
    ↓
[2] HR Review          →  HRReport (gaps, recommendations, overall_score)
    ↓
[3] Hallucination Check (optional)
    ↓
[4] ★ Q&A Generator ★  →  QAResponse (classified questions, grounded answers, confidence)
```

### Inputs (from existing system)

| Input | Source | Purpose |
|---|---|---|
| `ExtractedJDRequirements` | Generation service | Understand what the JD asks for |
| `SelectedBullet[]` | `ApplicationVersion` | Primary evidence pool (already JD-matched) |
| All `BulletBankEntry[]` | Bullet bank | Full evidence pool (for questions beyond resume scope) |
| `HRReport.gaps[]` | HR Reviewer | Know which requirements are unaddressed |
| `HRReport.overall_recommendation` | HR Reviewer | Calibrate confidence |
| `UserProfile` | Profile table | Name, seniority, target titles, emphasis skills |
| `SkillsBank` | Skills bank table | Validated skill inventory |
| User-provided writing sample OR tone preset | New input | Tone adaptation |
| Application questions | New input | The questions to answer |

### Outputs

```python
QAResponse:
  questions: QAQuestionResult[]
  tone_profile: ToneProfile          # extracted or preset
  generation_metadata: dict           # model, tokens, timestamp

QAQuestionResult:
  question_text: str
  question_type: "behavioral" | "fit_motivation" | "skill_validation" | "gap_probing" | "logistics" | "sensitive"
  answer_text: str                    # final polished answer
  answer_strategy: "strong_match" | "partial_match" | "gap_reframe" | "decline"
  confidence: float                   # 0.0–1.0
  evidence_bullets: EvidenceBullet[]  # which bullets grounded this answer
  gap_acknowledged: bool              # whether answer explicitly addresses a gap
  warnings: str[]                     # e.g., "No direct experience found"

EvidenceBullet:
  bullet_id: str
  bullet_text: str
  relevance: "direct" | "adjacent" | "transferable"

ToneProfile:
  source: "writing_sample" | "preset"
  avg_sentence_length: float
  vocabulary_level: "simple" | "moderate" | "sophisticated"
  formality: float                    # 0.0 (casual) – 1.0 (formal)
  punctuation_style: str              # e.g., "minimal dashes, frequent semicolons"
  sample_markers: str[]               # characteristic phrases/patterns
```

### New Files to Create

**Backend:**

| File | Purpose |
|---|---|
| `backend/app/models/qa_generator.py` | SQLAlchemy models (`QASession`, `QAQuestionResult`) |
| `backend/app/schemas/qa_generator.py` | Pydantic request/response schemas |
| `backend/app/services/qa_generator_service.py` | Core pipeline service |
| `backend/app/services/tone_service.py` | Tone extraction + application + presets |
| `backend/app/routes/qa_generator.py` | API routes |
| `backend/app/prompts/qa_generator_v1.txt` | Main generation prompt |
| `backend/app/prompts/tone_extractor_v1.txt` | Tone analysis prompt |

**Frontend:**

| File | Purpose |
|---|---|
| `frontend/src/types/qaGenerator.ts` | TypeScript interfaces |
| `frontend/src/api/qaGenerator.ts` | API client |
| `frontend/src/hooks/useQAGenerator.ts` | React hook |
| `frontend/src/components/application/QAGeneratorPage.tsx` | Main page component |
| `frontend/src/components/application/QAQuestionInput.tsx` | Question entry component |
| `frontend/src/components/application/QAAnswerCard.tsx` | Answer display card |
| `frontend/src/components/application/ToneSampleInput.tsx` | Writing sample collection |
| `frontend/src/stores/qaGeneratorStore.ts` | Zustand store |

### Database Schema

```python
class QASession(Base):
    __tablename__ = "qa_sessions"
    session_id: Mapped[str]          # PK, uuid
    application_id: Mapped[str]      # FK → applications
    version_id: Mapped[str]          # FK → application_versions
    tone_source: Mapped[str]         # "writing_sample" | "preset"
    tone_preset: Mapped[str | None]  # preset name if applicable
    writing_sample: Mapped[str | None]
    tone_profile: Mapped[dict | None]  # JSON, extracted ToneProfile
    created_at: Mapped[datetime]

class QAQuestionResult(Base):
    __tablename__ = "qa_question_results"
    result_id: Mapped[str]           # PK, uuid
    session_id: Mapped[str]          # FK → qa_sessions
    question_text: Mapped[str]
    question_type: Mapped[str]       # classification
    answer_text: Mapped[str]
    answer_strategy: Mapped[str]
    confidence: Mapped[float]
    evidence_bullets: Mapped[list]   # JSON array of {bullet_id, bullet_text, relevance}
    gap_acknowledged: Mapped[bool]
    warnings: Mapped[list]           # JSON array of strings
    was_edited: Mapped[bool]         # default False
    was_copied: Mapped[bool]         # default False
    created_at: Mapped[datetime]
```

Create a single Alembic migration adding both tables.

### Configuration

Add to `backend/app/config.py` following the existing per-module pattern:
- `qa_provider`: "anthropic" | "openai"
- `qa_model`: str
- `qa_temperature`: float
- `qa_max_tokens`: int

---

## SECTION 2 — QUESTION PROCESSING PIPELINE

### Step-by-step flow

```
Questions + Writing Sample + ApplicationVersion + HRReport
    ↓
┌─────────────────────────────────────────┐
│ Step 1: QUESTION CLASSIFICATION         │
│  Classify each question by type         │
│  Split multi-part questions             │
│  Flag sensitive questions               │
└─────────────────┬───────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│ Step 2: EVIDENCE MAPPING                │
│  For each question:                     │
│    - Search selected_bullets (primary)  │
│    - Search full bullet_bank (fallback) │
│    - Check HR gaps for known weaknesses │
│    - Tag evidence as direct/adjacent/   │
│      transferable                       │
└─────────────────┬───────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│ Step 3: ANSWER STRATEGY DECISION        │
│  Per question:                          │
│    - strong_match: ≥1 direct evidence   │
│    - partial_match: adjacent/transfer-  │
│      able evidence only                 │
│    - gap_reframe: no evidence, reframe  │
│      using related experience           │
│    - decline: sensitive/logistics, give │
│      neutral professional response      │
└─────────────────┬───────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│ Step 4: ANSWER GENERATION (LLM)        │
│  Single LLM call per question batch:   │
│    - Bullet bank XML as context        │
│    - Per-question: type, strategy,     │
│      evidence bullets, gap info        │
│    - Grounding rules enforced          │
│    - Controlled synthesis allowed for  │
│      framing/transitions only          │
└─────────────────┬───────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│ Step 5: TONE ADAPTATION (LLM)          │
│  Apply extracted tone profile:         │
│    - Adjust sentence structure         │
│    - Match vocabulary level            │
│    - Match formality                   │
│    - DO NOT change facts or claims     │
└─────────────────┬───────────────────────┘
                  ↓
┌─────────────────────────────────────────┐
│ Step 6: FINAL POLISH                   │
│  - Remove AI-sounding phrases          │
│  - Ensure natural flow                 │
│  - Verify no new claims introduced     │
│  - Assign confidence score             │
└─────────────────┘
```

### Step 1: Question Classification

Single LLM call with all questions. Classify each into:

| Type | Description | Example |
|---|---|---|
| `behavioral` | Past experience, STAR format expected | "Tell me about a time you led a team through a challenge" |
| `fit_motivation` | Why this role/company | "Why do you want to work at X?" |
| `skill_validation` | Specific technical/domain expertise | "Describe your experience with Kubernetes" |
| `gap_probing` | Tests for weakness the JD implies | "Have you worked with real-time systems?" |
| `logistics` | Availability, relocation, visa | "When can you start?" |
| `sensitive` | Salary, protected characteristics | "What are your salary expectations?" |

**Multi-part handling:** If a question contains multiple sub-questions (detected by enumeration, semicolons, or "and also"), split into sub-questions, classify and answer each, then merge back into a single coherent response.

### Step 2: Evidence Mapping

**Algorithm:**
1. For each classified question, extract the key requirement/skill being asked about
2. Search `selected_bullets` first (these are already JD-matched and highest relevance)
3. If insufficient evidence, search full `bullet_bank` for related bullets
4. Cross-reference against `HRReport.gaps[]` — if the question targets a known gap, flag it immediately
5. Tag each found bullet:
   - `direct` — bullet directly addresses the question's core requirement
   - `adjacent` — bullet is in the same domain but different specific skill
   - `transferable` — bullet demonstrates the underlying competency in a different context

**Output per question:** ordered list of `EvidenceBullet[]` plus a boolean `is_gap` flag.

### Step 3: Answer Strategy Decision

**Decision matrix:**

| Evidence Found | Gap in HRReport? | Strategy |
|---|---|---|
| ≥1 direct bullet | No | `strong_match` — lead with specific experience |
| Adjacent/transferable only | No | `partial_match` — lead with related experience, bridge to requirement |
| Adjacent/transferable only | Yes | `gap_reframe` — acknowledge gap, pivot to transferable skills + learning intent |
| No relevant bullets | Yes | `gap_reframe` — honest acknowledgment + enthusiasm to learn |
| N/A (logistics/sensitive) | N/A | `decline` — professional neutral response |

### Step 4: Answer Generation

Single batched LLM call. Prompt receives:
- Full bullet bank XML (same format as generation module)
- Per question: classification, strategy, evidence bullet IDs, gap flag, JD requirements context
- Grounding rules (derived from existing AH-1 through AH-7, adapted for Q&A)

**Controlled synthesis rules:**
- Transitions, framing sentences, and connecting language: ALLOWED (synthesis)
- Claims about experience, metrics, outcomes: MUST trace to a specific bullet
- Future intent, learning goals, enthusiasm: ALLOWED (subjective, not factual claims)
- Company-specific motivation: ALLOWED to reference public JD/company info provided by user

### Step 5: Tone Adaptation

Applied as a separate LLM pass to avoid conflating generation and style concerns. See Section 3 for full design.

### Step 6: Final Polish

**Rules for the polishing pass:**
- Remove phrases: "I believe", "I am confident that", "As an experienced professional", "Leveraging my expertise"
- Remove filler: "In today's fast-paced environment", "Going forward"
- Ensure first-person consistency
- Verify no new factual claims were introduced during tone adaptation (compare pre/post)
- Assign confidence score based on: evidence strength (0.4 weight), strategy type (0.3), question-evidence alignment (0.3)

---

## SECTION 3 — TONE ADAPTATION DESIGN

### Writing Sample Collection

**Flow:**
1. User is prompted (optional) to paste 3–5 sentences of their own writing
2. Guidance shown: "Paste a paragraph from an email, cover letter, or LinkedIn post you've written. This helps us match your natural voice."
3. If provided → extract tone profile via LLM
4. If skipped → show tone preset selector

### Tone Feature Extraction

Dedicated LLM call with the `tone_extractor_v1.txt` prompt.

**Extracted features:**

| Feature | How Extracted | Example Values |
|---|---|---|
| `avg_sentence_length` | Count words per sentence, average | 12.5, 22.3 |
| `vocabulary_level` | Analyze word complexity distribution | "simple", "moderate", "sophisticated" |
| `formality` | Score based on contractions, slang, structure | 0.0–1.0 |
| `punctuation_style` | Note distinctive patterns | "uses em-dashes frequently, avoids semicolons" |
| `sample_markers` | Characteristic phrases/constructions | ["tends to start with action verbs", "uses rhetorical questions"] |

**Extraction prompt structure:**
```
<role>Linguistic analyst</role>
<task>Analyze writing sample, extract tone features</task>
<input>{writing_sample}</input>
<output_format>JSON with fields above</output_format>
```

### Tone Application Rules

The tone adaptation LLM call receives:
- The generated answer (from Step 4)
- The extracted `ToneProfile`
- Strict constraints:

```
TONE ADAPTATION CONSTRAINTS:
TA-1: You MUST NOT add, remove, or modify any factual claim
TA-2: You MUST NOT introduce new experiences, metrics, or achievements
TA-3: You MUST NOT change the meaning of any sentence
TA-4: You MAY adjust: sentence length, word choice (synonyms only), punctuation, paragraph structure
TA-5: You MAY add/remove filler words to match formality level
TA-6: The output must be the same answer, said in the user's voice
```

### Tone Presets (fallback when no writing sample provided)

| Preset | Sentence Length | Vocabulary | Formality | Style |
|---|---|---|---|---|
| Concise | Short (8–12 words) | Simple | 0.6 | Direct, no fluff |
| Balanced | Medium (15–20 words) | Moderate | 0.7 | Professional default |
| Detailed | Long (20–30 words) | Moderate-sophisticated | 0.8 | Thorough, structured |
| Informal | Medium (12–18 words) | Simple | 0.3 | Conversational, contractions OK |
| Formal | Long (18–25 words) | Sophisticated | 0.95 | No contractions, precise language |

Each preset maps to a pre-defined `ToneProfile` object stored as constants in `backend/app/services/tone_service.py`.

---

## SECTION 4 — PROMPT DESIGN STRATEGY

### Prompt File: `qa_generator_v1.txt`

**Structure:**

```
<role>
  Expert career coach and application writer.
  You write answers to job application questions grounded entirely in the candidate's real experience.
</role>

<rules>
  QA-AH-1: Every claim about experience MUST trace to a specific bullet in the bullet bank
  QA-AH-2: You MUST NOT invent projects, metrics, team sizes, or outcomes
  QA-AH-3: Metrics must appear exactly as in source bullet — no rounding, no approximation
  QA-AH-4: You MUST NOT claim experience with technologies/tools not in the skills bank or bullets
  QA-AH-5: Company names, product names, and role titles must match source exactly
  QA-AH-6: If the answer strategy is "gap_reframe", you MUST explicitly acknowledge the gap before pivoting
  QA-AH-7: Subjective statements (enthusiasm, interest, motivation) are allowed — factual claims are not
</rules>

<synthesis_rules>
  QA-S-1: Connecting language between evidence points — ALLOWED
  QA-S-2: Framing sentences ("In my role at X, I...") — ALLOWED if role exists in bank
  QA-S-3: Future intent ("I'm eager to...") — ALLOWED (not a factual claim)
  QA-S-4: Generalizing across multiple bullets ("Throughout my career...") — ALLOWED if all referenced bullets exist
  QA-S-5: STAR format structuring — ALLOWED (Situation/Task/Action/Result from bullet evidence)
</synthesis_rules>

<gap_handling>
  QA-G-1: If strategy is "gap_reframe": first sentence must acknowledge the gap honestly
  QA-G-2: Second part pivots to transferable/adjacent experience
  QA-G-3: Third part shows learning intent or enthusiasm
  QA-G-4: NEVER use phrases like "While I haven't directly..." as a disguise for fabrication
  QA-G-5: If truly no relevant experience exists, say so plainly and briefly
</gap_handling>

<answer_format>
  - behavioral: STAR format (150–300 words)
  - fit_motivation: 2–3 paragraphs connecting experience to role (100–200 words)
  - skill_validation: specific examples with metrics (100–250 words)
  - gap_probing: honest + reframe (80–150 words)
  - logistics: brief, factual (1–2 sentences)
  - sensitive: professional deflection (1–2 sentences)
</answer_format>

<input>
  {user_profile_content}
  {bullet_bank_content}
  {skills_bank_content}
  {extracted_jd_requirements}
  {hr_gaps}
  {questions_with_classification_and_evidence}
</input>

<output_format>
  JSON array of { question_text, answer_text, evidence_bullet_ids[], gap_acknowledged }
</output_format>
```

### Prompt File: `tone_extractor_v1.txt`

**Structure:**
```
<role>Linguistic analyst</role>
<task>Extract tone features from writing sample</task>
<rules>
  - Analyze only stylistic features, not content
  - Output must be objective measurements
</rules>
<input>{writing_sample}</input>
<output_format>ToneProfile JSON</output_format>
```

### Prompt Injection Prevention

All prompts follow the existing pattern of template variable replacement at runtime. Variables injected by the service layer, never by user input directly. User-provided questions must be wrapped in `<user_questions>` XML tags to prevent prompt injection.

---

## SECTION 5 — UI / UX DESIGN

### A. Entry Point

New tab in `ApplicationWorkspaceLayout`, alongside existing tabs.

**Route:** `/applications/:applicationId/qa`

```
Tabs: [ Recommendations | HR Review | Export Preview | Q&A ]
```

**Visibility:** Tab appears only after HR Review has been completed (needs `HRReport` data). Show disabled state with tooltip "Complete HR Review first" if review hasn't run.

**Update `frontend/src/App.tsx`:** Add route for `QAGeneratorPage` under the application workspace layout.

### B. Writing Sample Collection

**UX flow:**
1. First time user opens Q&A tab → show a card:
   - Title: "Match Your Writing Voice"
   - Subtitle: "Paste 3–5 sentences you've written (email, cover letter, LinkedIn post) so answers sound like you."
   - Textarea (min 50 chars, max 1000 chars)
   - Character counter
   - "Analyze My Tone" button → runs tone extraction, shows extracted profile summary
   - "Skip — Choose a Preset" link → reveals preset radio buttons
2. Tone profile persists per application (stored on `QASession` model)
3. User can change tone later via a "Change Tone" button in the Q&A page header

**Validation:** If sample is too short (<50 chars), show inline warning: "Please provide at least 3 sentences for accurate tone matching."

### C. Question Input

- Textarea with placeholder: "Paste your application questions here (one per line, or separated by numbers)"
- Support both formats:
  - One question per line
  - Numbered list (1. Question one 2. Question two)
- Auto-detect and split
- Show parsed question count: "3 questions detected"
- "Generate Answers" button (primary action)
- Batch limit: 10 questions per batch (performance guard)
- Allow adding more questions after initial generation

### D. Output Display

Per-question answer card (`QAAnswerCard`):

```
┌─────────────────────────────────────────────────┐
│ Q: Tell me about a time you led a team...       │
│ Type: Behavioral    Strategy: Strong Match  ●●●○│
│                                                 │
│ [Editable rich-text area with the answer]       │
│                                                 │
│ Based on:                                       │
│   • "Led 8-person engineering team at Acme..."  │
│   • "Delivered project 2 weeks ahead of..."     │
│                                                 │
│ [Copy] [Regenerate] [Edit Tone ▾]               │
└─────────────────────────────────────────────────┘
```

**Key elements:**
- Question displayed at top
- Classification badge + strategy badge
- Confidence indicator (3-dot scale: high/medium/low — no numeric score shown to user)
- Answer in editable TipTap rich-text field (reuse existing TipTap setup from bullet editing)
- "Based on" section: collapsible list of source bullets (transparency)
- Action buttons:
  - **Copy:** copies plain text to clipboard, toast confirmation
  - **Regenerate:** re-runs generation for this single question
  - **Edit Tone:** dropdown to switch tone preset or re-paste writing sample

### E. Transparency

- Show confidence as a 3-level visual indicator (high/medium/low), NOT a numeric score
- Show "Based on your experience in [company/role]" for each evidence bullet used
- If `gap_acknowledged` is true, show an amber badge: "Gap addressed — review carefully"
- Do NOT show raw LLM internals or prompt details

### F. Error States

| State | Display |
|---|---|
| No relevant experience for any question | Yellow banner: "We couldn't find relevant experience for this question. The answer acknowledges this gap — you may want to skip this question or provide additional context." |
| Low confidence (<0.3) | Amber badge on card: "Low confidence — review and edit recommended" |
| HR Review not completed | Disabled tab with tooltip |
| LLM failure | Red banner with retry button |
| No bullets in bank | Redirect to bullet bank with message |

---

## SECTION 6 — EDGE CASE HANDLING

### No Relevant Bullets

- Strategy automatically set to `gap_reframe`
- Answer honestly states lack of direct experience
- If ANY adjacent experience exists, pivots to that
- If truly nothing: "I don't have direct experience with [X], but I'm eager to develop this skill, building on my foundation in [closest adjacent area]."
- Confidence set to 0.15
- Warning: "No direct experience found in your bullet bank"

### Conflicting Bullets

- If two bullets state different metrics for the same project (e.g., "team of 6" vs "team of 8"), use the MORE RECENT bullet
- Flag conflict in `warnings[]`: "Conflicting data found — using most recent entry"
- Never average or combine conflicting metrics

### Vague Questions

For questions like "Tell me about yourself":
- Classify as `fit_motivation`
- Use `selected_bullets` (top relevance) + summary from `ApplicationVersion` to construct a JD-aligned narrative
- Draw from top 3–5 bullets by relevance score
- Strategy: `strong_match` (uses JD + bullets)

### Multi-Part Questions

- Step 1 classification splits into sub-questions
- Each sub-question gets independent evidence mapping and strategy
- Final answer merges sub-answers into a single coherent response with natural transitions
- All evidence bullets from all sub-answers aggregated in the evidence list

### Sensitive Questions

**Salary:** "I'd prefer to discuss compensation after we've explored mutual fit. I'm open to a conversation about a package that reflects the role's responsibilities and my experience."

**Visa/work authorization:** "I'd be happy to discuss work authorization details at the appropriate stage of the process."

**Personal/protected characteristics:** Strategy `decline`. Generic professional deflection. Warning added: "This question may touch on sensitive/protected topics."

---

## SECTION 7 — TESTING STRATEGY

### A. Unit Tests

**File: `backend/tests/test_qa_generator_service.py`**

| Test | What It Validates |
|---|---|
| `test_classify_behavioral_question` | "Tell me about a time..." → `behavioral` |
| `test_classify_fit_motivation` | "Why do you want to work here?" → `fit_motivation` |
| `test_classify_skill_validation` | "Describe your experience with Python" → `skill_validation` |
| `test_classify_gap_probing` | "Have you used X?" (X not in skills) → `gap_probing` |
| `test_classify_logistics` | "When can you start?" → `logistics` |
| `test_classify_sensitive` | "What's your current salary?" → `sensitive` |
| `test_multipart_split` | Multi-part question → correctly split sub-questions |
| `test_evidence_mapping_direct` | Bullet about Python leadership → maps to Python leadership question |
| `test_evidence_mapping_adjacent` | Java bullet → partial match for Kotlin question |
| `test_evidence_mapping_no_match` | No bullets about ML → empty evidence |
| `test_strategy_strong_match` | Direct evidence, no gap → `strong_match` |
| `test_strategy_gap_reframe` | No evidence, known HR gap → `gap_reframe` |

**File: `backend/tests/test_tone_service.py`**

| Test | What It Validates |
|---|---|
| `test_extract_formal_tone` | Formal writing sample → formality > 0.8 |
| `test_extract_informal_tone` | Casual sample → formality < 0.4 |
| `test_preset_concise_profile` | "concise" preset → correct ToneProfile values |
| `test_tone_application_preserves_facts` | Tone-adapted answer contains all original metrics |
| `test_tone_application_changes_style` | Adapted answer has different sentence structure |

### B. Integration Tests

**File: `backend/tests/test_qa_generator_integration.py`**

| Test | What It Validates |
|---|---|
| `test_full_pipeline_behavioral` | Question → classification → evidence → strategy → answer → tone → polished output |
| `test_full_pipeline_gap` | Gap question → honest acknowledgment in output |
| `test_full_pipeline_batch` | 5 questions → 5 answers, all with evidence citations |
| `test_api_endpoint_success` | POST to `/api/applications/{id}/versions/{vid}/qa` returns 200 with correct schema |
| `test_api_endpoint_no_hr_review` | Returns 400 if HR review hasn't run |
| `test_persistence` | QASession and results saved to DB, retrievable via GET |

### C. Regression Tests

**File: `backend/tests/test_qa_generator_regression.py`**

| Test | What It Validates |
|---|---|
| `test_no_hallucinated_metrics` | All numbers in answers exist in source bullets |
| `test_no_hallucinated_companies` | All company names in answers exist in bullet bank |
| `test_no_hallucinated_technologies` | All tech names in answers exist in skills bank or bullets |
| `test_gap_reframe_acknowledges_gap` | When strategy is `gap_reframe`, first sentence contains gap acknowledgment |
| `test_tone_does_not_add_facts` | Entity extraction on pre/post tone adaptation — no new entities |
| `test_answer_consistent_with_resume` | Claims in Q&A answers don't contradict resume version |
| `test_no_ai_phrases` | Output doesn't contain "As an AI", "I believe", "Leveraging my expertise" |

### D. Explicit Test Scenarios

**Scenario 1: Behavioral question, strong match**
```
Question: "Tell me about a time you improved a system's performance"
Bullet bank contains: "Optimized API response times by 40% at Acme Corp by implementing Redis caching layer, reducing P95 latency from 800ms to 480ms"
Expected: STAR-formatted answer citing the exact 40% improvement, Redis, and the P95 numbers
Strategy: strong_match
Confidence: ≥ 0.8
```

**Scenario 2: Behavioral question, gap**
```
Question: "Describe your experience managing a remote team across time zones"
Bullet bank contains: Team leadership bullets, but all co-located
HR Report gap: "Remote team management" flagged
Expected: Acknowledges no remote-specific experience, pivots to general leadership experience, mentions eagerness to apply collaboration skills in distributed setting
Strategy: gap_reframe
Confidence: 0.2–0.4
gap_acknowledged: true
```

**Scenario 3: Skill question, partial match**
```
Question: "What is your experience with Kubernetes?"
Bullet bank contains: Docker experience, CI/CD pipeline work, but no Kubernetes specifically
Skills bank: Docker listed, Kubernetes not listed
Expected: Describes Docker/containerization experience, CI/CD work, positions as adjacent; does NOT claim Kubernetes experience
Strategy: partial_match
Confidence: 0.4–0.6
```

**Scenario 4: Motivation question**
```
Question: "Why are you interested in this role at TechCo?"
JD mentions: ML platform, scale, impact
Bullet bank: ML-adjacent bullets exist
Expected: Connects specific experience to JD requirements, references company by name (from JD), expresses genuine interest grounded in career trajectory
Strategy: strong_match (uses JD + bullets)
Confidence: ≥ 0.7
```

**Scenario 5: No data at all**
```
Question: "Describe your experience with quantum computing"
Bullet bank: No quantum computing bullets
Skills bank: No quantum computing skills
Expected: Brief honest answer: "I don't have direct experience with quantum computing. My background in [closest field from bullets] has given me [transferable skill], and I'm motivated to explore this area."
Strategy: gap_reframe
Confidence: 0.1–0.2
Warnings: ["No direct experience found in your bullet bank"]
```

---

## SECTION 8 — EVALUATION METRICS

### Measurable Success Criteria

| Metric | Target | How to Measure |
|---|---|---|
| **Hallucination rate** | <2% of answers contain ungrounded claims | Automated: run hallucination checker (adapted) on Q&A outputs; compare entities/metrics in answer vs. bullet bank |
| **Answer relevance** | >85% of answers address the question asked | LLM-as-judge evaluation: "Does this answer address the question? Score 1–5" on test set |
| **Tone similarity** | >0.7 cosine similarity between sample and output style features | Extract same tone features from output, compare to input ToneProfile |
| **User edit rate** | <40% of answers edited before use | Track: `(answers_edited / answers_generated)` — store both original and final text |
| **Evidence coverage** | >90% of strong_match answers cite ≥1 bullet | Automated: check `evidence_bullets` is non-empty for strong_match strategy |
| **Gap honesty rate** | 100% of gap_reframe answers contain acknowledgment | Automated: check `gap_acknowledged` flag + first-sentence analysis |
| **Copy rate** | >60% of answers copied (indicates usefulness) | Track copy button clicks per answer |
| **AI-phrase detection** | 0 instances of blacklisted phrases | Regex scan of outputs against blocklist |

### Tracking Implementation

Add columns to `QAQuestionResult` model (already included in schema above):
- `was_edited: bool` — set to true if user modifies the answer
- `was_copied: bool` — set to true on copy action

Frontend sends PATCH requests on edit/copy events.

---

## SECTION 9 — SAFETY & CONSTRAINTS

### Anti-Hallucination Rules (Q&A-specific)

```
QA-AH-1: Every factual claim MUST trace to a bullet_id in evidence_bullets
QA-AH-2: Metrics (numbers, percentages, durations) must appear EXACTLY as in source
QA-AH-3: Company names, product names, technologies must exist in bullet bank or skills bank
QA-AH-4: Role titles and team sizes must match source bullets
QA-AH-5: "Throughout my career" generalizations must be supported by ≥2 bullets
QA-AH-6: No invented STAR scenarios — Situation/Task must come from real bullet context
```

### Honest Gap Handling Rules

```
QA-G-1: NEVER claim experience that doesn't exist in the bullet bank
QA-G-2: NEVER disguise lack of experience with vague language ("extensive background in adjacent areas")
QA-G-3: Gap acknowledgment must be in the FIRST sentence, not buried
QA-G-4: Reframing must use real, cited experience — not generic statements
QA-G-5: Learning intent is allowed; false confidence is not
```

### Anti-Over-Optimization Rules

```
QA-O-1: Do not use more than 2 buzzwords per answer
QA-O-2: Do not start more than 1 answer with "Throughout my career" in a batch
QA-O-3: Vary sentence openings — no more than 2 answers starting the same way
QA-O-4: Do not use superlatives ("best", "most innovative") unless directly from a bullet
QA-O-5: Answers should sound like a person talking, not a resume being read aloud
```

### Resume Alignment Rules

```
QA-R-1: Claims in Q&A answers must not contradict the generated resume
QA-R-2: If the resume omitted a bullet (low relevance), Q&A can still use it — but must not contradict resume claims
QA-R-3: Job titles, date ranges, and company names must be consistent between resume and Q&A
```

---

## SECTION 10 — IMPLEMENTATION ORDER

This is the recommended build order. Each step is independently testable.

| Step | Task | Dependencies |
|---|---|---|
| 1 | Database models + Alembic migration (`QASession`, `QAQuestionResult`) | None |
| 2 | Pydantic request/response schemas | Step 1 |
| 3 | Prompt files (`qa_generator_v1.txt`, `tone_extractor_v1.txt`) with all rules | None |
| 4 | `tone_service.py` — tone extraction LLM call + preset definitions | Step 3 |
| 5 | `qa_generator_service.py` — full pipeline (Steps 1–6 from Section 2) | Steps 2, 3, 4 |
| 6 | `qa_generator.py` routes — POST generate, GET results, PATCH edit/copy tracking | Step 5 |
| 7 | Register routes in `main.py`, add config to `config.py` | Step 6 |
| 8 | Frontend TypeScript interfaces + API client | Steps 6, 7 |
| 9 | Zustand store (`qaGeneratorStore.ts`) | Step 8 |
| 10 | Frontend components — `QAGeneratorPage`, `QAQuestionInput`, `ToneSampleInput`, `QAAnswerCard` | Steps 8, 9 |
| 11 | Add Q&A tab + route to `ApplicationWorkspaceLayout` and `App.tsx` | Step 10 |
| 12 | Unit tests — classification, evidence mapping, strategy decision, tone extraction | Steps 4, 5 |
| 13 | Integration tests — full pipeline, API endpoints, persistence | Steps 6, 7 |
| 14 | Regression tests — hallucination checks, tone safety, consistency | Steps 12, 13 |

Steps 1–7 (backend) and Steps 8–11 (frontend) can be parallelized once the Pydantic schemas (Step 2) are defined.

---

## API ROUTES

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/applications/{application_id}/versions/{version_id}/qa/generate` | Run full Q&A pipeline |
| `GET` | `/api/applications/{application_id}/versions/{version_id}/qa` | Get existing QASession + results |
| `POST` | `/api/applications/{application_id}/versions/{version_id}/qa/regenerate/{result_id}` | Regenerate single answer |
| `PATCH` | `/api/applications/{application_id}/versions/{version_id}/qa/results/{result_id}` | Update answer (edit/copy tracking) |
| `POST` | `/api/qa/extract-tone` | Extract tone profile from writing sample (standalone, not version-specific) |

### Request Schema: Generate

```json
{
  "questions": ["Question 1", "Question 2"],
  "tone_source": "writing_sample" | "preset",
  "writing_sample": "optional string, 50-1000 chars",
  "tone_preset": "concise" | "balanced" | "detailed" | "informal" | "formal"
}
```

### Response Schema: Generate

```json
{
  "session_id": "uuid",
  "tone_profile": { ToneProfile },
  "questions": [
    {
      "result_id": "uuid",
      "question_text": "...",
      "question_type": "behavioral",
      "answer_text": "...",
      "answer_strategy": "strong_match",
      "confidence": 0.85,
      "evidence_bullets": [
        { "bullet_id": "...", "bullet_text": "...", "relevance": "direct" }
      ],
      "gap_acknowledged": false,
      "warnings": []
    }
  ]
}
```
