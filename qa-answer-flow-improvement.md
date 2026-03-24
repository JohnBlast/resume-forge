# Fix: Structure-Guided Answers Must Flow Naturally, Not Echo Bullet Headers

## Problem

The classifier fix works — structure-guided questions now stay as one work item. But the **generated answer still mirrors the bullet structure**, producing labeled paragraphs with bold headers that echo each guide verbatim:

```
**Regarding the users:** The primary users were...
**The problem the product addressed:** These users had...
**Why the complexity was significant:** The complexity arose from...
**My specific contribution:** I launched Mosaic Scout by...
**The outcome we achieved:** The launch was highly successful...
```

This reads like a checklist being ticked off, not like a human telling a story. A real person answering this question would tell one narrative that naturally touches on users, problem, complexity, contribution, and outcome — without labeling each one.

### What good looks like

The same content, flowing naturally:

> At BEHAVOX, I led the launch of Mosaic Scout, an AI-powered data discovery platform built for front-office professionals at our Tier 1-2 banking clients. These users needed to generate reports, charts, and tables from complex financial datasets but typically lacked the technical expertise to do so, often relying on engineering teams for custom reports.
>
> The challenge was substantial — we were integrating LLM technology with existing financial data systems in a regulated banking environment, balancing stringent data security requirements with creating an interface intuitive enough for non-technical users yet powerful enough for sophisticated financial analysis. On top of that, the underlying data model needed to handle Bloomberg and Reuters market data while supporting downstream ML pipelines.
>
> I secured CEO sponsorship and drove the key architecture decisions, partnering closely with Quants, Engineering, and banking customers. I architected and deployed the AI-ready data model that enabled ML pipelines and feature engineering at scale, and managed the Bloomberg and Reuters integration that proved crucial for the platform's financial capabilities.
>
> The results were strong — we migrated 4 of our 8 global banking clients to the NextGen platform, reduced feature-related client requests by approximately 70%, and established the foundation that enabled downstream AI products including our Bond Recommender system.

Notice: same facts, same evidence, no headers, natural transitions, reads like someone talking.

---

## Root Cause

The problem is in `qa_generator_v1.txt`. The current `<structure_guide_rules>` say:

```
QA-SG-3: Use the guides to organize your answer. Each guide becomes a paragraph or section.
```

This tells the LLM to map guides 1:1 to paragraphs. The LLM then adds bold labels to make the structure explicit. The instruction is too mechanical.

Additionally, the prompt has no **anti-pattern rules** — nothing telling the LLM what NOT to do. It needs explicit guidance to avoid echoing guide text as headers.

---

## Files to Modify

| File | Change |
|---|---|
| `backend/app/prompts/qa_generator_v1.txt` | Rewrite `<structure_guide_rules>` to demand narrative flow; add anti-pattern rules |
| `backend/app/prompts/qa_polish_v1.txt` | Add rule to strip residual section headers that echo guide text |

No Python code changes needed — this is purely a prompt quality issue.

---

## Change 1: Rewrite `<structure_guide_rules>` in `qa_generator_v1.txt`

**File:** `backend/app/prompts/qa_generator_v1.txt`

### Current (lines 24–33):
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

### Replace with:
```xml
<structure_guide_rules>
QA-SG-1: When a question includes "structure_guides", your answer MUST address ALL listed guides
         within ONE cohesive narrative. The guides tell you what TOPICS to cover, not how to
         FORMAT the answer.

QA-SG-2: Write as a person telling a story, not as someone filling out a form.
         The answer should read like a natural spoken response in an interview —
         one continuous narrative with smooth transitions between topics.

QA-SG-3: For behavioral questions, use STAR format (Situation → Task → Action → Result)
         and let the guide topics emerge naturally within that arc.
         For skill_validation questions, lead with the most relevant experience and
         let other guide topics weave in as supporting detail.

QA-SG-4: If the guides ask about an aspect you have no evidence for, acknowledge it
         briefly and honestly within the narrative flow. Do not skip it silently.

QA-SG-5: The reader should NOT be able to tell that structure guides existed.
         If someone could draw lines between your paragraphs and the original bullet
         points, the answer is too mechanical. Blend and interleave topics.

ANTI-PATTERNS — do NOT do any of the following:
QA-SG-N1: Do NOT use the guide text as bold headers or section labels.
          Bad: "**Regarding the users:**", "**The problem the product addressed:**"
QA-SG-N2: Do NOT start paragraphs with reformulations of the guide text.
          Bad: "The complexity was significant because...", "My specific contribution was..."
QA-SG-N3: Do NOT follow the guide order mechanically. Reorder for narrative flow.
          A natural story about a project might start with the problem, mention users in
          context, weave in complexity as you describe the work, and end with outcomes.
QA-SG-N4: Do NOT use transitional phrases that signal you're moving to the "next guide."
          Bad: "Moving on to...", "In terms of...", "As for..."
QA-SG-N5: Do NOT produce one paragraph per guide. Some guides naturally merge (e.g., users
          and problem are often part of the same setup). Others split across the narrative.
</structure_guide_rules>
```

### Why this works:
- The old rules said "each guide becomes a paragraph" — directly causing the 1:1 mapping problem.
- The new rules frame guides as **topics to cover**, not **sections to produce**.
- The explicit anti-pattern rules (SG-N1 through SG-N5) prevent the specific bad behaviors seen in the output.
- The instruction "the reader should NOT be able to tell that structure guides existed" gives the LLM a clear quality bar.

---

## Change 2: Update `qa_polish_v1.txt` as a safety net

**File:** `backend/app/prompts/qa_polish_v1.txt`

The polish step is the last defense. If the generator still produces guide-echoing headers, the polish step should strip them.

### Current (full file):
```xml
<role>Editor removing AI-sounding phrasing</role>
<task>Polish the text for natural human voice. Do not change facts, numbers, company names, or metrics.</task>

<rules>
Remove phrases like: "I believe", "I am confident that", "As an experienced professional", "Leveraging my expertise", "In today's fast-paced environment", "Going forward"
Keep first-person consistency.
Do not add new claims.
</rules>

<text>
{answer_text}
</text>

<output_format>
Return ONLY the polished plain text. No JSON. No markdown fences.
</output_format>
</output>
```

### Replace with:
```xml
<role>Editor polishing for natural human voice</role>
<task>Polish the text so it reads like a real person talking in an interview. Do not change facts, numbers, company names, or metrics.</task>

<rules>
REMOVE AI-sounding phrases:
- "I believe", "I am confident that", "As an experienced professional"
- "Leveraging my expertise", "In today's fast-paced environment", "Going forward"
- "I'd be happy to share", "I'm pleased to describe"

REMOVE mechanical structure markers:
- Bold section headers that label answer parts (e.g., "**Regarding the users:**", "**My contribution:**", "**The outcome:**")
- Transitional phrases that signal topic switching: "Moving on to...", "In terms of...", "As for...", "With respect to..."
- Paragraph openings that echo a question's sub-points: "The complexity was significant because...", "My specific contribution was..."
  Rewrite these as natural narrative transitions instead of removing them entirely.

ENSURE natural flow:
- The text should read as one continuous narrative, not as labeled sections
- Merge short paragraphs that address the same phase of a story
- Keep first-person consistency
- Do not add new claims
- Do not remove or alter any factual content, metrics, or specifics
</rules>

<text>
{answer_text}
</text>

<output_format>
Return ONLY the polished plain text. No JSON. No markdown fences.
</output_format>
</output>
```

### Why this matters:
- Even with improved generator rules, LLMs sometimes fall back to structured output. The polish step catches residual headers.
- The key addition is "REMOVE mechanical structure markers" — specifically targeting bold headers and guide-echoing paragraph openers.
- "Rewrite these as natural narrative transitions instead of removing them entirely" prevents the polish step from just deleting sentences, which would leave gaps.

---

## Testing

### Manual test cases to verify the fix:

**Test 1: The original B2B product question**
```
Input: "Tell us about a time you contributed to improving a complex B2B product
- Who were the users
- What problem the product solved
- Why it was complex
- What was your contribution
- What was the outcome"

Verify:
- [ ] Answer is one flowing narrative (no bold headers)
- [ ] All 5 guide topics are addressed
- [ ] No paragraph starts with a reformulation of a guide bullet
- [ ] Reads like someone talking in an interview
- [ ] All facts/metrics match source bullets
```

**Test 2: Investment Manager experience question**
```
Input: "Please provide a few details about your experience working with Investment Managers
We're particularly interested in understanding:
- The types of Investment Managers you've worked with
- The nature of your interactions
- Any products, platforms, or tools you built or managed for them
- An example of how their specific needs influenced your product decisions"

Verify:
- [ ] Answer is one narrative, not 4 labeled sections
- [ ] All 4 guide topics are covered
- [ ] Specific example is woven into the narrative, not isolated in its own section
```

**Test 3: Simple question (no guides) — regression check**
```
Input: "Why are you interested in this role?"

Verify:
- [ ] Answer is unchanged from current behavior
- [ ] No degradation in quality
```

**Test 4: Independent questions — regression check**
```
Input: "1. What is your availability? 2. Are you willing to relocate?"

Verify:
- [ ] Still produces two separate answers
- [ ] No impact from structure guide changes
```

### Automated checks to add:

Add these to `backend/tests/test_qa_generator_regression.py`:

```python
def test_no_guide_echo_headers():
    """Generated answers must not contain bold headers that echo structure guide text."""
    # After generating an answer for a structure-guided question,
    # check that the answer does not contain patterns like:
    #   **Regarding the users:**
    #   **The problem:**
    #   **My contribution:**
    #   **The outcome:**
    import re
    bold_header_pattern = re.compile(r'\*\*[^*]{5,50}:\*\*')
    # answer_text should have zero matches
    assert not bold_header_pattern.search(answer_text), \
        f"Answer contains guide-echoing bold headers: {bold_header_pattern.findall(answer_text)}"


def test_no_guide_echo_paragraph_openers():
    """Paragraphs should not start with reformulations of structure guide text."""
    bad_openers = [
        "Regarding the",
        "In terms of",
        "As for the",
        "Moving on to",
        "With respect to",
        "The complexity was significant",
        "My specific contribution",
        "The outcome we achieved",
        "The problem the product addressed",
    ]
    paragraphs = answer_text.split("\n\n")
    for para in paragraphs:
        stripped = para.strip()
        for opener in bad_openers:
            assert not stripped.startswith(opener), \
                f"Paragraph starts with guide-echoing opener: '{opener}'"
```

---

## Summary

| What | Where | Why |
|---|---|---|
| Rewrite `<structure_guide_rules>` with narrative-flow focus + anti-patterns | `qa_generator_v1.txt` | Stops the generator from mapping guides 1:1 to labeled paragraphs |
| Add "REMOVE mechanical structure markers" rules | `qa_polish_v1.txt` | Safety net catches residual headers if generator still produces them |
| 4 manual test cases | QA after deployment | Verify natural flow for guided, simple, and independent questions |
| 2 automated regression tests | `test_qa_generator_regression.py` | Catch bold-header and guide-echo regressions going forward |

**No Python code changes needed.** This is a prompt-only fix across 2 files.
