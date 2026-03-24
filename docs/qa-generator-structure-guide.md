# Q&A Generator: Structure Guide for Multi-Part Prompts

This document explains how the ResumeForge Q&A generator works, how the LLM pipeline handles application questions, and the **critical distinction** between structural bullet guides and separate questions. It is intended for another model or developer making changes to prompts, classification, or generation logic.

---

## 1. What the Q&A Feature Does

The Q&A generator produces interview-style answers to job application questions. Each answer is grounded in the candidate's bullet bank, HR review, and profile. The pipeline:

1. **Input**: User supplies a list of questions (one per text field in the UI).
2. **Classification**: LLM classifies each question (behavioral, fit_motivation, skill_validation, gap_probing, logistics, sensitive) and may split into sub-questions.
3. **Evidence mapping**: For each classified question, the system finds relevant bullets from the bank.
4. **Generation**: One LLM call produces all answers in a JSON array.
5. **Tone adaptation + polish**: Per-answer LLM calls adapt tone and polish text.

Each **work item** after classification/flattening gets **one answer**. The bug occurs when the classifier wrongly treats structural bullet guides as separate questions.

---

## 2. The Structural Problem: Bullets as Guides vs. Separate Questions

Many application prompts have a **main question** with **bullet sub-points** that are **answer structure guides**, not additional questions. The employer expects **one coherent answer** that addresses all the bullets as sections or paragraphs.

### Example 1: Behavioral Prompt with Structure Guides

**User pastes into one field:**

```
Tell us about a time you contributed to improving a complex B2B product
- Who were the users
- What problem the product solved
- Why it was complex
- What was your contribution
- What was the outcome
```

**Intended behavior**: One answer (e.g. STAR format) that naturally covers users, problem, complexity, contribution, and outcome.

**Actual behavior (bug)**: The classifier sees "multiple enumerated parts" and splits them into `sub_questions`. `_flatten_classified` turns each bullet into its own work item. Result: **6 separate answers** instead of one, each answering a fragment ("Who were the users", "What problem the product solved", etc.) — fragmented and poor UX.

### Example 2: Skill Validation Prompt with Structure Guides

**User pastes into one field:**

```
Please provide a few details about your experience working with Investment Managers
We're particularly interested in understanding:

- The types of Investment Managers you've worked with (e.g. asset managers, hedge funds, pension funds, etc)
- The nature of your interactions (e.g. user research, product discovery, implementation, post-launch feedback)
- Any products, platforms, or tools you built or managed for them
- An example of how their specific needs influenced your product decisions
```

**Intended behavior**: One answer with paragraphs or sections covering types, interactions, products/tools, and an example.

**Actual behavior (bug)**: Classifier splits into 5+ sub_questions. Each bullet becomes its own answer. Fragmented output.

---

## 3. How the Current Pipeline Treats These Prompts

### Classifier prompt (`qa_classify_v1.txt`)

The prompt currently says:

```
<task>Classify each question and split multi-part questions into sub-questions when needed.</task>
...
If the input had multiple enumerated parts, split into sub_questions and use the parent question_text as a short label or first line.
```

This instruction causes the model to treat bullet lists as "multiple enumerated parts" and produce `sub_questions` for each line. That is appropriate only when the employer is literally asking several distinct questions (e.g. "1. What is your availability? 2. Are you willing to relocate? 3. Do you require visa sponsorship?"). It is **wrong** when bullets are structural hints for a single answer.

### Flattening (`_flatten_classified`)

```python
def _flatten_classified(rows, skill_names):
    for row in rows:
        subs = row.get("sub_questions")
        if isinstance(subs, list) and subs:
            for s in subs:
                out.append({"question_text": s.strip(), "question_type": qt})  # Each → separate work item
        else:
            out.append({"question_text": q, "question_type": qt})
```

Each `sub_question` becomes a separate work item → separate answer.

### Generator prompt (`qa_generator_v1.txt`)

The generator receives a `questions_block` like:

```
Question 1:
  text: Who were the users
  type: behavioral
  ...
Question 2:
  text: What problem the product solved
  type: behavioral
  ...
```

So it sees a list of tiny questions and produces short, disjoint answers. The full prompt and bullet structure are lost.

---

## 4. Semantics: When to Split vs. When to Keep as One

| Pattern | Split? | Rationale |
|--------|--------|-----------|
| Main question + bullet sub-points (e.g. "Tell us about a time... - Who... - What...") | **No** | Bullets are **structure guides** for one answer |
| Numbered list of genuinely different questions (e.g. "1. Availability? 2. Relocation? 3. Visa?") | **Yes** | Each is a distinct, standalone question |
| Multiple paragraphs with bullets under one umbrella (e.g. "Experience with Investment Managers - types, interactions, products, example") | **No** | One holistic answer expected |
| Explicitly separate prompts (e.g. two unrelated essay questions) | **Yes** | User enters them in separate fields; each is its own question |

**Rule of thumb**: If the bullets describe *what to include* in the answer (structure), keep as one. If they are independent questions that could stand alone, split.

---

## 5. What the Classifier Should Do Instead

The classifier should:

1. **Classify** the main question (behavioral, skill_validation, etc.).
2. **NOT split** when bullets are answer-structure guides. In that case:
   - `question_text` = the full prompt including bullets (or a concise label + note that bullets are structure hints).
   - `sub_questions` = **omit** or empty.
3. **Split** only when the input is clearly multiple independent questions (e.g. numbered list of unrelated items).

### Suggested classifier instruction change

Replace the current split rule with something like:

```
Do NOT split when bullet points are structure guides (e.g. "Tell us about a time... - Who were the users - What problem..."). 
Those bullets tell the candidate what to cover in one answer. Keep as a single question with the full text.
Only split when the input is clearly multiple independent questions (e.g. "1. Availability? 2. Relocation? 3. Visa?").
```

---

## 6. What the Generator Should Receive

For a multi-part prompt with structure guides, the generator should see:

```
Question 1:
  text: Tell us about a time you contributed to improving a complex B2B product
        - Who were the users
        - What problem the product solved
        - Why it was complex
        - What was your contribution
        - What was the outcome
  type: behavioral
  strategy: strong_match
  ...
```

So it can produce **one answer** that addresses all bullets as sections (e.g. STAR with paragraphs for each aspect).

---

## 7. Summary for a Fixing Model

- **Problem**: `qa_classify_v1.txt` instructs splitting "multiple enumerated parts" into `sub_questions`. Bullet structure guides get split, producing many tiny answers.
- **Fix**: Update the classifier prompt to treat bullet sub-points as **answer structure guides**, not sub-questions. Only split when the input is clearly multiple independent questions.
- **Data**: App `app_9bf2d25ebe0f` was affected when the user pasted the two prompts above; the classifier produced ~12 work items instead of 2.
- **Files**: `backend/app/prompts/qa_classify_v1.txt`, `backend/app/services/qa_generator_service.py` (`_flatten_classified`, `_classify_batch_llm`).
