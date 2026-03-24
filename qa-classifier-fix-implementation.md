# Fix: Q&A Classifier Must Not Split Structure Guides Into Separate Questions

## Problem

When a user pastes a question like:

```
Tell us about a time you contributed to improving a complex B2B product
- Who were the users
- What problem the product solved
- Why it was complex
- What was your contribution
- What was the outcome
```

The classifier treats each bullet as a separate `sub_question`. The `_flatten_classified` function then creates a separate work item per bullet. The generator receives 6 tiny questions instead of 1, producing 6 fragmented answers instead of one coherent STAR-format response.

**Root cause:** Two things are broken:
1. The classifier prompt (`qa_classify_v1.txt`) tells the LLM to split "multiple enumerated parts" into `sub_questions` — it cannot distinguish structure guides from genuinely independent questions.
2. The `_flatten_classified` function blindly expands every `sub_question` into its own work item with no concept of "keep together."

---

## Files to Modify

| File | Change |
|---|---|
| `backend/app/prompts/qa_classify_v1.txt` | Rewrite classification prompt with structure-guide awareness |
| `backend/app/services/qa_generator_service.py` | Update `_flatten_classified` to handle the new classifier output schema; update `questions_block` building to pass structure hints to the generator |
| `backend/app/prompts/qa_generator_v1.txt` | Add instruction for handling questions that include structure guides |

---

## Change 1: Rewrite `qa_classify_v1.txt`

**File:** `backend/app/prompts/qa_classify_v1.txt`

Replace the entire prompt with the following structure. The key change is teaching the LLM the difference between **structure guides** (bullet points telling the candidate what to cover in ONE answer) and **independent sub-questions** (genuinely separate questions that need separate answers).

### New prompt structure:

```
<role>Classifier for job application screening questions</role>

<task>
Classify each question by type. Determine whether bullet points or sub-parts are
STRUCTURE GUIDES (telling the candidate what to cover in one answer) or
INDEPENDENT QUESTIONS (genuinely separate questions needing separate answers).
</task>

<types>
behavioral — past experience, STAR format expected
fit_motivation — why this role/company
skill_validation — specific technical/domain expertise
gap_probing — tests for weakness the JD implies
logistics — availability, relocation, visa
sensitive — salary, protected characteristics
</types>

<splitting_rules>
CRITICAL: Most application questions with bullet points are STRUCTURE GUIDES, not independent questions.

STRUCTURE GUIDES (DO NOT SPLIT — keep as one question):
- Bullets that describe what to include in one answer
- Bullets that are aspects/dimensions of a single topic
- Bullets preceded by "Tell us about...", "Describe...", "Please provide details about..."
- Bullets that use phrases like "We're particularly interested in understanding:"
- Bullets that would produce an incoherent answer if answered in isolation
  (e.g., "Who were the users" alone makes no sense without the parent question)

Examples of STRUCTURE GUIDES (one answer expected):
  "Tell us about a time you improved a B2B product
   - Who were the users
   - What problem the product solved
   - What was your contribution"
  → ONE question. Bullets are answer structure hints.

  "Describe your experience with Investment Managers
   - Types of IMs you've worked with
   - Nature of your interactions
   - Products you built for them"
  → ONE question. Bullets are aspects to cover.

INDEPENDENT QUESTIONS (SPLIT into separate questions):
- Numbered items that are clearly unrelated topics
- Items that can each stand alone as a complete question
- Items that would each produce a self-contained answer

Examples of INDEPENDENT QUESTIONS (separate answers expected):
  "1. What is your availability to start?
   2. Are you willing to relocate?
   3. Do you require visa sponsorship?"
  → THREE separate questions. Each is independent.

  "Why are you interested in this role?
   What is your greatest technical achievement?"
  → TWO separate questions. Different topics entirely.

When in doubt, DO NOT SPLIT. It is better to produce one comprehensive answer
than to fragment a structured prompt into meaningless pieces.
</splitting_rules>

<user_questions>
{user_questions_xml}
</user_questions>

<output_format>
Return ONLY valid JSON array. Each object:
{
  "question_text": "the full question text including any bullet points/sub-parts",
  "question_type": "one of the types above",
  "has_structure_guides": true/false,
  "structure_guides": ["bullet 1", "bullet 2"] or omit if none,
  "independent_sub_questions": ["question 1", "question 2"] or omit if not splitting
}

RULES:
- If bullets are STRUCTURE GUIDES: set has_structure_guides=true, put them in structure_guides array,
  and keep question_text as the FULL original text (main question + all bullets).
  Do NOT populate independent_sub_questions.
- If items are INDEPENDENT QUESTIONS: set has_structure_guides=false, put them in independent_sub_questions array.
  Do NOT populate structure_guides.
- If the question is a simple single-part question: omit both structure_guides and independent_sub_questions.

No markdown fences. No other text.
</output_format>
```

### Why this works:
- The old prompt had one vague rule ("split enumerated parts"). The new prompt has explicit examples of both patterns with a decision framework.
- The `has_structure_guides` flag gives the Python code a clear signal for how to handle each case.
- The `structure_guides` array preserves the bullet points so the generator can use them as answer-structure instructions.
- The `independent_sub_questions` array replaces the old `sub_questions` field, only used for genuinely separate questions.

---

## Change 2: Update `_flatten_classified` in `qa_generator_service.py`

**File:** `backend/app/services/qa_generator_service.py`
**Function:** `_flatten_classified` (line ~317)

### Current code (broken):
```python
def _flatten_classified(rows: list[dict[str, Any]], skill_names: set[str]) -> list[dict[str, Any]]:
    """Expand sub_questions; each item: question_text, question_type."""
    out: list[dict[str, Any]] = []
    for row in rows:
        qt = str(row.get("question_type") or infer_question_type_heuristic(str(row.get("question_text", "")), skill_names))
        subs = row.get("sub_questions")
        if isinstance(subs, list) and subs:
            for s in subs:
                if isinstance(s, str) and s.strip():
                    out.append({"question_text": s.strip(), "question_type": qt})
        else:
            q = str(row.get("question_text") or "").strip()
            if q:
                out.append({"question_text": q, "question_type": qt})
    return out
```

### Replace with:
```python
def _flatten_classified(rows: list[dict[str, Any]], skill_names: set[str]) -> list[dict[str, Any]]:
    """Flatten classified questions into work items.

    - Structure guides: kept as ONE work item with the full question text
      and structure_guides passed through so the generator knows what aspects to cover.
    - Independent sub-questions: expanded into separate work items (one answer each).
    - Simple questions: passed through as-is.
    """
    out: list[dict[str, Any]] = []
    for row in rows:
        qt = str(
            row.get("question_type")
            or infer_question_type_heuristic(str(row.get("question_text", "")), skill_names)
        )
        q = str(row.get("question_text") or "").strip()

        # Case 1: Question has structure guides — keep as ONE work item
        if row.get("has_structure_guides") and row.get("structure_guides"):
            guides = row["structure_guides"]
            if isinstance(guides, list):
                out.append({
                    "question_text": q,
                    "question_type": qt,
                    "structure_guides": [str(g).strip() for g in guides if str(g).strip()],
                })
            else:
                # Malformed guides, treat as simple question
                if q:
                    out.append({"question_text": q, "question_type": qt})

        # Case 2: Genuinely independent sub-questions — expand into separate work items
        elif row.get("independent_sub_questions"):
            subs = row["independent_sub_questions"]
            if isinstance(subs, list) and subs:
                for s in subs:
                    s_text = str(s).strip()
                    if s_text:
                        out.append({
                            "question_text": s_text,
                            "question_type": str(
                                infer_question_type_heuristic(s_text, skill_names) or qt
                            ),
                        })
            elif q:
                out.append({"question_text": q, "question_type": qt})

        # Case 3: Legacy format with sub_questions (backward compat during transition)
        elif row.get("sub_questions"):
            subs = row["sub_questions"]
            if isinstance(subs, list) and subs:
                for s in subs:
                    if isinstance(s, str) and s.strip():
                        out.append({"question_text": s.strip(), "question_type": qt})
            elif q:
                out.append({"question_text": q, "question_type": qt})

        # Case 4: Simple single question
        else:
            if q:
                out.append({"question_text": q, "question_type": qt})

    return out
```

### Key differences:
- Structure-guided questions stay as ONE work item with their `structure_guides` array preserved.
- Independent sub-questions still get expanded (correct behavior for "1. Availability? 2. Relocation?").
- Legacy `sub_questions` field still handled for backward compatibility in case old cached classifier results exist.

---

## Change 3: Update `questions_block` building (same file)

**File:** `backend/app/services/qa_generator_service.py`
**Location:** The block starting around line ~505 that builds `q_block_parts`

### Current code:
```python
q_block_parts = []
for i, w in enumerate(work):
    ev_lines = "\n".join(
        f'  - id={e.bullet_id} relevance={e.relevance} text="{e.bullet_text[:220]}"'
        for e in w.evidence
    )
    q_block_parts.append(
        f"Question {i+1}:\n"
        f"  text: {w.question_text}\n"
        f"  type: {w.question_type}\n"
        f"  strategy: {w.strategy}\n"
        f"  gap_flag: {w.gap_hit}\n"
        f"  evidence:\n{ev_lines or '  (none)'}\n"
    )
```

### Replace with:
```python
q_block_parts = []
for i, w in enumerate(work):
    ev_lines = "\n".join(
        f'  - id={e.bullet_id} relevance={e.relevance} text="{e.bullet_text[:220]}"'
        for e in w.evidence
    )
    # Include structure guides if present so the generator knows
    # what aspects to cover in the answer
    guides_block = ""
    if hasattr(w, "structure_guides") and w.structure_guides:
        guides_lines = "\n".join(f"    - {g}" for g in w.structure_guides)
        guides_block = f"  structure_guides (cover ALL of these in your answer):\n{guides_lines}\n"

    q_block_parts.append(
        f"Question {i+1}:\n"
        f"  text: {w.question_text}\n"
        f"  type: {w.question_type}\n"
        f"  strategy: {w.strategy}\n"
        f"  gap_flag: {w.gap_hit}\n"
        f"{guides_block}"
        f"  evidence:\n{ev_lines or '  (none)'}\n"
    )
```

### Also update the `_WorkItem` dataclass/NamedTuple

Find where `_WorkItem` is defined (it should be earlier in the file) and add `structure_guides`:

```python
# Add this field to _WorkItem:
structure_guides: list[str] = field(default_factory=list)  # if dataclass
# or
structure_guides: list[str] = []  # if NamedTuple with defaults
```

### Also update where work items are created (~line 456–473):

```python
work: list[_WorkItem] = []
for row in flat:
    qtext = row["question_text"]
    qtype = str(row.get("question_type") or infer_question_type_heuristic(qtext, skill_names))
    ev, gap_hit, warns = map_evidence_for_question(qtext, selected_ids, bank_by_id, hr_gap_texts)
    ov = max((_overlap(qtext, bank_by_id[e.bullet_id].bullet_text) for e in ev), default=0.0)
    strat = decide_strategy(qtype, ev, gap_hit)
    work.append(
        _WorkItem(
            question_text=qtext,
            question_type=qtype,
            evidence=ev,
            gap_hit=gap_hit,
            warnings=warns,
            strategy=strat,
            overlap_hint=ov,
            structure_guides=row.get("structure_guides", []),  # ← ADD THIS
        )
    )
```

---

## Change 4: Update `qa_generator_v1.txt` to handle structure guides

**File:** `backend/app/prompts/qa_generator_v1.txt`

Add this section between the existing `</synthesis_rules>` and `<gap_handling>` tags:

```xml
<structure_guide_rules>
QA-SG-1: When a question includes "structure_guides", your answer MUST address ALL listed guides
         as sections or natural paragraphs within ONE cohesive answer.
QA-SG-2: Do NOT produce a separate answer per guide — produce ONE answer that covers all guides.
QA-SG-3: Use the guides to organize your answer. Each guide becomes a paragraph or section.
         For behavioral questions, weave the guides into STAR format naturally.
QA-SG-4: If the guides ask about aspects you have no evidence for, acknowledge that specific
         aspect honestly rather than skipping it silently.
QA-SG-5: The answer should read as one flowing response, not as a list of disconnected mini-answers.
</structure_guide_rules>
```

Also update the `<answer_format>` section to account for structure-guided questions being longer:

```xml
<answer_format>
  - behavioral: STAR format (150–300 words; up to 500 if structure_guides present)
  - fit_motivation: 2–3 paragraphs connecting experience to role (100–200 words; up to 350 if structure_guides present)
  - skill_validation: specific examples with metrics (100–250 words; up to 400 if structure_guides present)
  - gap_probing: honest + reframe (80–150 words)
  - logistics: brief, factual (1–2 sentences)
  - sensitive: professional deflection (1–2 sentences)
</answer_format>
```

---

## Change 5: Evidence mapping should use full question text for structure-guided questions

**File:** `backend/app/services/qa_generator_service.py`
**Function:** `map_evidence_for_question` (find it in the file)

No structural change needed, but verify that when a structure-guided question is passed in, the full question text (including the bullet guide text) is used for evidence matching. Since `_flatten_classified` now keeps the full `question_text` for structure-guided questions, the evidence mapper will naturally receive more context and match better.

However, if the current evidence mapper only uses keyword overlap or simple text matching, consider this improvement: for structure-guided questions, also search for evidence matching each individual guide string. This gives broader coverage.

Add after the main evidence search:

```python
# If structure guides exist, also search for evidence matching each guide
structure_guides = row.get("structure_guides", [])
if structure_guides:
    for guide in structure_guides:
        guide_ev, _, _ = map_evidence_for_question(guide, selected_ids, bank_by_id, hr_gap_texts)
        for e in guide_ev:
            if e.bullet_id not in seen_ids:
                evidence.append(e)
                seen_ids.add(e.bullet_id)
```

This should be done in the work-item creation loop (~line 456), not inside `map_evidence_for_question` itself, to avoid recursion. Collect evidence from both the main question and each guide, deduplicate by `bullet_id`.

---

## Testing

### Test cases to add to `backend/tests/test_qa_generator_service.py`:

**1. Structure guide question stays as one work item:**
```python
def test_flatten_structure_guides_not_split():
    """Bullet sub-points that are structure guides must NOT be split into separate work items."""
    classified = [{
        "question_text": "Tell us about a time you contributed to improving a complex B2B product\n- Who were the users\n- What problem the product solved\n- Why it was complex\n- What was your contribution\n- What was the outcome",
        "question_type": "behavioral",
        "has_structure_guides": True,
        "structure_guides": [
            "Who were the users",
            "What problem the product solved",
            "Why it was complex",
            "What was your contribution",
            "What was the outcome"
        ]
    }]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 1, f"Expected 1 work item, got {len(flat)}"
    assert flat[0]["question_type"] == "behavioral"
    assert len(flat[0].get("structure_guides", [])) == 5
```

**2. Independent questions ARE split:**
```python
def test_flatten_independent_questions_split():
    """Genuinely independent questions must be split into separate work items."""
    classified = [{
        "question_text": "Application logistics",
        "question_type": "logistics",
        "has_structure_guides": False,
        "independent_sub_questions": [
            "What is your availability to start?",
            "Are you willing to relocate?",
            "Do you require visa sponsorship?"
        ]
    }]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 3
```

**3. Simple single question passes through:**
```python
def test_flatten_simple_question():
    """A simple question with no sub-parts passes through as-is."""
    classified = [{
        "question_text": "Why are you interested in this role?",
        "question_type": "fit_motivation"
    }]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 1
    assert flat[0]["question_text"] == "Why are you interested in this role?"
    assert "structure_guides" not in flat[0]
```

**4. Structure guides reach the generator prompt:**
```python
def test_questions_block_includes_structure_guides():
    """When a work item has structure_guides, the questions_block sent to the generator must include them."""
    # Build a work item with structure_guides and verify the questions_block
    # contains 'structure_guides (cover ALL of these in your answer):'
    # and lists each guide as a bullet.
    pass  # implement with actual work item construction
```

**5. Mixed batch — one structured, one simple, one independent:**
```python
def test_flatten_mixed_batch():
    """A batch with different question types is handled correctly."""
    classified = [
        {
            "question_text": "Tell us about a time you led a team\n- What was the challenge\n- What was the outcome",
            "question_type": "behavioral",
            "has_structure_guides": True,
            "structure_guides": ["What was the challenge", "What was the outcome"]
        },
        {
            "question_text": "Why do you want to work here?",
            "question_type": "fit_motivation"
        },
        {
            "question_text": "Logistics",
            "question_type": "logistics",
            "has_structure_guides": False,
            "independent_sub_questions": ["When can you start?", "Willing to relocate?"]
        }
    ]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 4  # 1 structured + 1 simple + 2 independent
    assert flat[0].get("structure_guides") == ["What was the challenge", "What was the outcome"]
    assert "structure_guides" not in flat[1]
    assert "structure_guides" not in flat[2]
    assert "structure_guides" not in flat[3]
```

**6. Regression: generated answer for structure-guided question covers all guides:**
```python
def test_structure_guided_answer_covers_all_guides():
    """The generated answer for a structure-guided question must mention/address all guide topics."""
    # This is an integration test that runs the full pipeline.
    # Verify that the single answer text references aspects from each structure guide.
    # Use keyword checks: if guides are ["users", "problem", "complexity", "contribution", "outcome"],
    # the answer should touch on each topic.
    pass  # implement as integration test with LLM call or mocked response
```

---

## Summary of Changes

| What | Where | Why |
|---|---|---|
| New classifier prompt with structure-guide awareness | `qa_classify_v1.txt` | Teaches LLM to distinguish "answer these aspects in one response" from "answer each separately" |
| New output schema: `has_structure_guides`, `structure_guides`, `independent_sub_questions` | `qa_classify_v1.txt` output format | Gives Python code an explicit signal for how to handle each case |
| Updated `_flatten_classified` | `qa_generator_service.py` | Preserves structure-guided questions as one work item; only splits genuinely independent questions |
| `structure_guides` field on `_WorkItem` | `qa_generator_service.py` | Carries guide info through to the generator prompt |
| Updated `questions_block` builder | `qa_generator_service.py` | Passes structure guides to the generator so it knows what aspects to cover |
| New `<structure_guide_rules>` in generator prompt | `qa_generator_v1.txt` | Tells the generator to produce one cohesive answer covering all guides |
| Updated word limits for structure-guided answers | `qa_generator_v1.txt` | Structure-guided answers need more space |
| Enhanced evidence mapping for guides | `qa_generator_service.py` | Searches for evidence matching each guide individually for better coverage |
| 6 new test cases | `test_qa_generator_service.py` | Validates correct splitting/non-splitting behavior and guide passthrough |
