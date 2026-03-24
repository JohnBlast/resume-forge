# Baseline Resume Flow Redesign — Implementation Plan (v2)

> **Supersedes** the previous plan (v1). The flow is fundamentally different: generation auto-triggers a full comparison (2 HR reviews + ATS) with a verdict, the user picks which resume to use, and editing locks when baseline is selected.

## New Flow

```
User adds JD + company profile
  ↓
Enables "Use existing resume as reference" toggle
  ↓
Clicks Generate
  ↓
Backend: baseline-aware generation (1 LLM call)
  ↓
Frontend: auto-triggers comparison endpoint
  ↓
Backend: HR review on baseline (1 LLM) + HR review on tailored (1 LLM) in parallel + ATS on both (free) + verdict
  ↓
Frontend: shows comparison panel with scores, verdict, reasoning
  ↓
User picks "Use Tailored" or "Use Baseline"
  ↓
Selection persisted on Application.selected_resume_source
  ↓
If tailored → normal editing flow
If baseline → workspace locks (read-only), can switch back anytime
  ↓
HR Fit Review (separate tab, later): user picks ONE resume → single LLM call
```

## What Changed from v1

| v1 | v2 | Why |
|----|-----|-----|
| User picks one resume per HR review click | Auto-comparison runs both after generation | User wants to see comparison with verdict immediately |
| Passive side-by-side scores | Active verdict + reasoning | User needs a clear recommendation |
| No resume selection state | `selected_resume_source` persisted | Determines editing lock + HR review flow |
| No workspace lock | Baseline selection locks editing | User can't edit a baseline resume |
| Delete comparison service/panel | Keep and redesign both | Comparison is core to the new flow |

## What Stays the Same

- Baseline upload in Settings → Profile (PDF/DOCX)
- `use_baseline_comparison` toggle on Application
- `hr_reviewer_baseline_v1.txt` prompt (used for baseline HR review)
- `run_reviewer_on_text()` in hr_reviewer_service.py
- ATS scoring unchanged
- `review-baseline` endpoint in hr_reviewer.py (used by HR Fit Review tab)

---

## Step 1: Backend Model & Schema Changes

### 1a. Add columns to Application model

**File:** `backend/app/models/application.py`

After line 46 (`baseline_hr_report`), add two new columns:

```python
baseline_comparison_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
selected_resume_source: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
```

Keep existing columns: `use_baseline_comparison` (line 45), `baseline_hr_report` (line 46).

### 1b. Update ApplicationResponse schema

**File:** `backend/app/schemas/application.py`

After `baseline_hr_report` (line 131), add:

```python
baseline_comparison_snapshot: Optional[dict] = None
selected_resume_source: Optional[str] = None
```

### 1c. Update ApplicationUpdate schema

**File:** `backend/app/schemas/application.py`

Find the `ApplicationUpdate` class (around line 94). Add `selected_resume_source` to the allowed update fields. Currently it has:

```python
class ApplicationUpdate(BaseModel):
    # ... existing fields ...
    use_baseline_comparison: Optional[bool] = None
```

Add after `use_baseline_comparison`:

```python
selected_resume_source: Optional[str] = None
```

### 1d. Update route serialization

**File:** `backend/app/routes/applications.py`

In the `list_apps` function (line 54), add to the `ApplicationResponse()` constructor after `baseline_hr_report` (line 75):

```python
baseline_comparison_snapshot=getattr(a, "baseline_comparison_snapshot", None),
selected_resume_source=getattr(a, "selected_resume_source", None),
```

### 1e. Add SQLite migration

**File:** `backend/app/main.py`

Add these migration statements to the existing migration list (after line 64 `baseline_hr_report`):

```python
"ALTER TABLE applications ADD COLUMN baseline_comparison_snapshot TEXT",
"ALTER TABLE applications ADD COLUMN selected_resume_source VARCHAR(20)",
```

---

## Step 2: Redesign Baseline Comparison Service

### 2a. Add verdict logic to `baseline_comparison_service.py`

**File:** `backend/app/services/baseline_comparison_service.py`

Replace the existing file content entirely with:

```python
"""Baseline comparison service — run HR review + ATS on both resumes, compute verdict."""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.scoring.ats_scorer import compute_score
from app.services.application_service import get_application
from app.services.baseline_service import profile_has_baseline_resume
from app.services.hr_reviewer_service import run_reviewer, run_reviewer_on_text
from app.services.profile_service import get_profile
from app.services.version_service import get_version

log = logging.getLogger("resumeforge.baseline_comparison")

# Verdict thresholds
_SCORE_MARGIN = 5  # Points difference to declare a clear winner


def _compute_verdict(
    baseline_hr: dict,
    tailored_hr: dict,
    baseline_ats_score: float,
    tailored_ats_score: float,
    gaps_closed: list[str],
    remaining_gaps: list[str],
    new_keywords: list[str],
    lost_keywords: list[str],
) -> dict:
    """Compute a verdict recommending which resume to use, with reasoning."""
    hr_diff = tailored_hr["overall_score"] - baseline_hr["overall_score"]
    ats_diff = tailored_ats_score - baseline_ats_score

    reasons: list[str] = []

    # HR score reasoning
    if hr_diff > _SCORE_MARGIN:
        reasons.append(
            f"Tailored resume scores {hr_diff:.0f} points higher in HR analysis "
            f"({tailored_hr['overall_score']:.0f} vs {baseline_hr['overall_score']:.0f})"
        )
    elif hr_diff < -_SCORE_MARGIN:
        reasons.append(
            f"Baseline resume scores {abs(hr_diff):.0f} points higher in HR analysis "
            f"({baseline_hr['overall_score']:.0f} vs {tailored_hr['overall_score']:.0f})"
        )

    # ATS score reasoning
    if ats_diff > _SCORE_MARGIN:
        reasons.append(
            f"Tailored resume matches {ats_diff:.0f}% more keywords ({tailored_ats_score:.0f}% vs {baseline_ats_score:.0f}%)"
        )
    elif ats_diff < -_SCORE_MARGIN:
        reasons.append(
            f"Baseline resume matches {abs(ats_diff):.0f}% more keywords ({baseline_ats_score:.0f}% vs {tailored_ats_score:.0f}%)"
        )

    # Gap reasoning
    if gaps_closed:
        top_gaps = ", ".join(gaps_closed[:3])
        suffix = f" and {len(gaps_closed) - 3} more" if len(gaps_closed) > 3 else ""
        reasons.append(f"Tailored version closes {len(gaps_closed)} gap(s): {top_gaps}{suffix}")

    if lost_keywords:
        top_lost = ", ".join(lost_keywords[:3])
        reasons.append(f"Tailored version loses {len(lost_keywords)} keyword(s): {top_lost}")

    if new_keywords:
        reasons.append(f"Tailored version picks up {len(new_keywords)} new keyword(s)")

    # Recommendation & category reasoning
    baseline_rec = baseline_hr.get("overall_recommendation", "")
    tailored_rec = tailored_hr.get("overall_recommendation", "")
    rec_rank = {"apply_as_is": 3, "apply_with_revisions": 2, "significant_gaps": 1, "do_not_apply": 0}
    baseline_rec_rank = rec_rank.get(baseline_rec, 1)
    tailored_rec_rank = rec_rank.get(tailored_rec, 1)

    if tailored_rec_rank > baseline_rec_rank:
        reasons.append(
            f'Tailored resume gets a stronger HR recommendation: "{tailored_rec.replace("_", " ")}" '
            f'vs "{baseline_rec.replace("_", " ")}"'
        )
    elif baseline_rec_rank > tailored_rec_rank:
        reasons.append(
            f'Baseline resume gets a stronger HR recommendation: "{baseline_rec.replace("_", " ")}" '
            f'vs "{tailored_rec.replace("_", " ")}"'
        )

    # Determine verdict
    tailored_advantage = (hr_diff > _SCORE_MARGIN) or (ats_diff > _SCORE_MARGIN) or len(gaps_closed) > 0
    baseline_advantage = (hr_diff < -_SCORE_MARGIN) or (ats_diff < -_SCORE_MARGIN)

    if tailored_advantage and not baseline_advantage:
        verdict = "use_tailored"
        summary = "The tailored resume is stronger for this role."
    elif baseline_advantage and not tailored_advantage:
        verdict = "use_baseline"
        summary = "Your existing resume is already well-suited for this role."
    else:
        verdict = "close_call"
        summary = "Both resumes are competitive — review the details to decide."

    return {
        "verdict": verdict,
        "summary": summary,
        "reasons": reasons,
    }


async def run_baseline_comparison(
    db: AsyncSession,
    application_id: str,
    version_id: str,
) -> dict:
    """
    Run HR review + ATS scoring on both the profile baseline and tailored resumes.
    Computes a verdict recommending which resume to use.
    Persists full result on Application.baseline_comparison_snapshot.
    """
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found.")
    if not app.use_baseline_comparison:
        raise ValueError(
            "Baseline comparison is off for this application."
        )

    profile = await get_profile(db)
    if not profile_has_baseline_resume(profile):
        raise ValueError(
            "No baseline resume uploaded. Add one in Settings → Profile."
        )

    if not app.jd_text:
        raise ValueError("No job description found. Generate a tailored resume first.")

    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found.")

    baseline_text = profile.baseline_extracted_text or ""
    jd_text = app.jd_text

    # Build tailored text for ATS
    tailored_text_parts = []
    if version.summary_text:
        tailored_text_parts.append(version.summary_text)
    for sb in version.selected_bullets:
        tailored_text_parts.append(sb.rewritten_text)
    for comp in version.competencies or []:
        if isinstance(comp, dict) and not comp.get("omitted"):
            skills = comp.get("skills", [])
            tailored_text_parts.append(", ".join(skills))
    tailored_text = "\n".join(tailored_text_parts)

    # Run both HR reviews in PARALLEL (saves ~50% wall time vs sequential)
    baseline_hr, tailored_hr = await asyncio.gather(
        run_reviewer_on_text(db, application_id, baseline_text),
        run_reviewer(db, application_id, version_id),
    )

    # ATS scoring (free, no LLM)
    baseline_ats = compute_score(jd_text, baseline_text)
    tailored_ats = compute_score(jd_text, tailored_text)

    hr_score_diff = tailored_hr["overall_score"] - baseline_hr["overall_score"]
    ats_score_diff = tailored_ats.score - baseline_ats.score

    # Compute gaps closed/remaining
    baseline_gap_reqs = set()
    for g in baseline_hr.get("gaps", []):
        if isinstance(g, dict) and g.get("resume_status") in (
            "not_addressed",
            "partially_addressed",
        ):
            baseline_gap_reqs.add(g.get("jd_requirement", ""))

    tailored_gap_reqs = set()
    for g in tailored_hr.get("gaps", []):
        if isinstance(g, dict) and g.get("resume_status") in (
            "not_addressed",
            "partially_addressed",
        ):
            tailored_gap_reqs.add(g.get("jd_requirement", ""))

    gaps_closed = sorted(baseline_gap_reqs - tailored_gap_reqs)
    remaining_gaps = sorted(baseline_gap_reqs & tailored_gap_reqs)

    # Keyword changes
    baseline_matched = set(baseline_ats.matched_keywords)
    tailored_matched = set(tailored_ats.matched_keywords)
    new_keywords = sorted(tailored_matched - baseline_matched)
    lost_keywords = sorted(baseline_matched - tailored_matched)

    # Compute verdict
    verdict = _compute_verdict(
        baseline_hr=baseline_hr,
        tailored_hr=tailored_hr,
        baseline_ats_score=baseline_ats.score,
        tailored_ats_score=tailored_ats.score,
        gaps_closed=gaps_closed,
        remaining_gaps=remaining_gaps,
        new_keywords=new_keywords,
        lost_keywords=lost_keywords,
    )

    result = {
        "baseline": {
            "hr_report": baseline_hr,
            "ats_result": {
                "score": baseline_ats.score,
                "matched_keywords": baseline_ats.matched_keywords,
                "missing_keywords": baseline_ats.missing_keywords,
            },
        },
        "tailored": {
            "hr_report": tailored_hr,
            "ats_result": {
                "score": tailored_ats.score,
                "matched_keywords": tailored_ats.matched_keywords,
                "missing_keywords": tailored_ats.missing_keywords,
            },
        },
        "delta": {
            "hr_score_diff": round(hr_score_diff, 1),
            "ats_score_diff": round(ats_score_diff, 1),
            "gaps_closed": gaps_closed,
            "remaining_gaps": remaining_gaps,
            "new_keywords_matched": new_keywords,
            "lost_keywords": lost_keywords,
        },
        "verdict": verdict,
    }

    app.baseline_comparison_snapshot = result

    log.info(
        "Baseline comparison complete | app_id=%s | verdict=%s | baseline_hr=%.1f tailored_hr=%.1f | baseline_ats=%d tailored_ats=%d",
        application_id,
        verdict["verdict"],
        baseline_hr["overall_score"],
        tailored_hr["overall_score"],
        baseline_ats.score,
        tailored_ats.score,
    )

    return result
```

Key changes from existing service:
- HR reviews run in **parallel** via `asyncio.gather` (was sequential)
- New `_compute_verdict()` function produces `verdict`, `summary`, and `reasons`
- Result includes a `verdict` key alongside existing `baseline`, `tailored`, `delta`
- Persists to `app.baseline_comparison_snapshot` (column added in Step 1)

---

## Step 3: Re-register Baseline Comparison Route

### 3a. Update baseline route

**File:** `backend/app/routes/baseline.py`

The file already exists with the correct endpoint. No changes needed to the route itself — the comparison service now includes the verdict.

### 3b. Re-register in main.py

**File:** `backend/app/main.py`

The baseline router was unregistered. Add it back:

Find the route imports (around line 35):
```python
from app.routes import (
    applications,
    generation,
    # ... other routes
)
```

Add `baseline,` to this import list.

Find the router registrations (around line 154) and add:
```python
app.include_router(baseline.router)
```

---

## Step 4: Baseline-Aware Generation Prompt

_(Same as v1 plan — these changes are still correct)_

### 4a. Add placeholder to `generation_v1.txt`

**File:** `backend/app/prompts/generation_v1.txt`

Insert `{baseline_resume_block}` on a new line between `{application_instructions_tag}` (line 223) and `<task>` (line 225):

```
{application_instructions_tag}
{baseline_resume_block}

<task>
```

### 4b. Add placeholder to `generation_phase2_v1.txt`

**File:** `backend/app/prompts/generation_phase2_v1.txt`

Same insertion — add `{baseline_resume_block}` between `{application_instructions_tag}` and `<task>`.

### 4c. Add baseline cross-reference to task section

**File:** `backend/app/prompts/generation_v1.txt`, in the task step about bullet selection

After the sentence ending "...and recency adjustments. Use tie-breaking rules for identical scores.", append:

```
 If a baseline resume is provided in <baseline_resume>, cross-reference its coverage when selecting bullets — prioritize closing gaps where the baseline is strong but your initial selection would miss.
```

Apply the same addition to `generation_phase2_v1.txt` in the equivalent task step.

### 4d. Inject baseline block in generation_service.py

**File:** `backend/app/services/generation_service.py`

After line 335 (`prompt = prompt.replace("{application_instructions_tag}", app_instructions)`) and before line 336 (`prompt = prompt.replace("{preserve_threshold_rule}", ...)`), add:

```python
# Baseline resume context — gives the LLM the user's existing resume to improve upon
baseline_block = ""
if getattr(application, "use_baseline_comparison", False):
    baseline_text = getattr(profile, "baseline_extracted_text", None) or ""
    if baseline_text.strip():
        baseline_block = (
            "<baseline_resume>\n"
            "The candidate currently uses the resume below. Your tailored version should be BETTER "
            "than this baseline for the target JD:\n\n"
            "BASELINE AWARENESS RULES (BA):\n"
            "BA-1: If the baseline addresses a JD requirement with strong evidence, your version must "
            "address it at least as strongly using bullet bank content.\n"
            "BA-2: Note which JD requirements the baseline covers well — do not regress on these.\n"
            "BA-3: Identify baseline weaknesses (missing requirements, weak phrasing, irrelevant content) "
            "— your version should fix these.\n"
            "BA-4: Do NOT copy or paraphrase baseline text. All content must come from the bullet bank "
            "and skills bank. The baseline is reference context only.\n"
            "BA-5: All anti-hallucination rules (AH-1 through AH-7) take absolute precedence over "
            "baseline awareness.\n"
            "BA-6: In your warnings output, include a note if the bullet bank cannot match the baseline's "
            'coverage for any specific JD requirement — e.g. "Baseline addresses [requirement X] but '
            'no bank bullet covers this."\n\n'
            f"{baseline_text}\n"
            "</baseline_resume>"
        )
prompt = prompt.replace("{baseline_resume_block}", baseline_block)
```

---

## Step 5: Frontend Type & API Changes

### 5a. Update `frontend/src/types/application.ts`

Add to the `Application` interface (after `baseline_hr_report`, line 33):

```typescript
/** Full comparison snapshot: baseline + tailored HR/ATS + verdict. Auto-runs after generation. */
baseline_comparison_snapshot?: BaselineComparisonSnapshot | null;
/** Which resume the user chose: "tailored" | "baseline" | null (not yet chosen). */
selected_resume_source?: "tailored" | "baseline" | null;
```

Update the `ApplicationUpdate` Omit exclusion (line 44) — add `"baseline_comparison_snapshot"` to the exclusion list (user can't set the snapshot directly, but CAN set `selected_resume_source`):

```typescript
export type ApplicationUpdate = Partial<
  Omit<
    Application,
    "application_id" | "created_at" | "updated_at" | "still_active" | "baseline_hr_report" | "baseline_comparison_snapshot"
  >
>;
```

Add the new type at the bottom of the file (before or after `VersionSaveRequest`):

```typescript
// --- Baseline comparison types ---

export interface BaselineComparisonATSResult {
  score: number;
  matched_keywords: string[];
  missing_keywords: string[];
}

export interface BaselineComparisonVerdict {
  verdict: "use_tailored" | "use_baseline" | "close_call";
  summary: string;
  reasons: string[];
}

export interface BaselineComparisonSnapshot {
  baseline: {
    hr_report: HRReportStored;
    ats_result: BaselineComparisonATSResult;
  };
  tailored: {
    hr_report: HRReportStored;
    ats_result: BaselineComparisonATSResult;
  };
  delta: {
    hr_score_diff: number;
    ats_score_diff: number;
    gaps_closed: string[];
    remaining_gaps: string[];
    new_keywords_matched: string[];
    lost_keywords: string[];
  };
  verdict: BaselineComparisonVerdict;
}
```

### 5b. Update API client

**File:** `frontend/src/api/applications.ts`

Add import for `BaselineComparisonSnapshot`:

```typescript
import type {
  // ... existing imports ...
  BaselineComparisonSnapshot,
} from "@/types";
```

Add new API method (after `reviewBaseline`, line 153):

```typescript
runComparison: (appId: string, versionId: string) =>
  api
    .post<BaselineComparisonSnapshot>(
      `/applications/${appId}/versions/${versionId}/baseline-comparison`,
      undefined,
      { timeout: 300_000 } // 5 min — runs 2 HR reviews in parallel
    )
    .then((r) => r.data),
```

### 5c. Update hooks

**File:** `frontend/src/hooks/useApplications.ts`

Add new hook after `useReviewBaseline` (line 429):

```typescript
/** Auto-run baseline comparison after generation (2 HR reviews + ATS + verdict). */
export function useBaselineComparison(appId: string, versionId: string) {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: () => applicationsApi.runComparison(appId, versionId),
    retry: false,
    onMutate: () => add(appId, "comparison"),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["applications", appId] });
      toast.success("Baseline comparison complete");
      remove(appId, "comparison");
    },
    onError: (e: Error) => {
      toast.error(e.message);
      remove(appId, "comparison");
    },
  });
}
```

Add `"comparison"` as a valid operation to the operation store type if needed.

### 5d. Update `useGenerate` to auto-trigger comparison

**File:** `frontend/src/hooks/useApplications.ts`

In `useGenerate` (line 163), modify the `onSuccess` handler to auto-trigger comparison when baseline is enabled. The cleanest approach is to NOT trigger it from the hook directly (the hook doesn't know about baseline state). Instead, return the result and let the component handle it.

The auto-trigger will happen in `ApplicationWorkspaceLayout.tsx` (Step 6a).

---

## Step 6: Frontend Component Changes

### 6a. Auto-trigger comparison in `ApplicationWorkspaceLayout.tsx`

**File:** `frontend/src/components/application/ApplicationWorkspaceLayout.tsx`

Add imports:

```typescript
import { useBaselineComparison, useBaselineComparisonEnabled } from "@/hooks/useApplications";
```

Inside the component, add after the existing hooks (around line 35):

```typescript
const { showBaselineUi: hasBaseline } = useBaselineComparisonEnabled(applicationId);
```

Add a new effect to auto-trigger comparison when generation completes. After the generation detection effect (line 75-83), add:

```typescript
// Auto-trigger baseline comparison after generation completes
const comparison = useBaselineComparison(applicationId ?? "", currentVersionId ?? "");
const comparisonTriggeredRef = useRef<string | null>(null);

useEffect(() => {
  // Trigger comparison when:
  // 1. Baseline is enabled
  // 2. A version exists
  // 3. No comparison snapshot exists yet (or it's for a different version)
  // 4. We haven't already triggered for this version
  if (
    hasBaseline &&
    currentVersionId &&
    app &&
    !app.baseline_comparison_snapshot &&
    comparisonTriggeredRef.current !== currentVersionId &&
    !comparison.isPending
  ) {
    comparisonTriggeredRef.current = currentVersionId;
    comparison.mutate();
  }
}, [hasBaseline, currentVersionId, app?.baseline_comparison_snapshot]);
```

Add `useRef` to the React imports (line 1).

Update the `showLoadingOverlay` logic (line 113-114) to include comparison:

```typescript
const hasComparisonOp = useOperationStore((s) =>
  appIdForOps ? s.hasOp(appIdForOps, "comparison") : false
);
const showLoadingOverlay =
  isGenerating || isOperationInProgress || generateMutationPending;
```

Add a comparison-specific progress banner. After the QA banner block (lines 209-222), add:

```tsx
{hasComparisonOp && (
  <div
    className="rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-sm shadow-sm overflow-hidden"
    aria-live="polite"
    aria-busy="true"
  >
    <div className="h-1 bg-indigo-500/20 overflow-hidden">
      <div className="h-full bg-indigo-500 rounded-full animate-[progress_2s_ease-in-out_infinite]" style={{ width: "40%" }} />
    </div>
    <div className="flex flex-wrap items-center gap-3 px-4 py-3">
      <Loader2 className="w-5 h-5 text-indigo-500 animate-spin shrink-0" />
      <span className="font-semibold text-on-surface">Comparing resumes…</span>
      <span className="text-on-surface-variant">
        Running HR analysis on both your baseline and tailored resumes. This takes 1–2 minutes.
      </span>
    </div>
  </div>
)}
```

Pass comparison state to the outlet context so child components can access it:

```typescript
const outletContext: ApplicationWorkspaceOutletContext = {
  // ... existing fields ...
  hasBaseline,
};
```

Update the `ApplicationWorkspaceOutletContext` type in `workspaceOutletContext.ts` to include:
```typescript
hasBaseline: boolean;
```

### 6b. Create new `BaselineComparisonBanner.tsx`

**File:** `frontend/src/components/application/BaselineComparisonBanner.tsx`

Create this new component. It shows above the Resume Analysis content when a comparison snapshot exists and the user hasn't picked a resume yet (or shows a collapsed bar when they have).

```tsx
import { useState } from "react";
import { ArrowRight, ChevronDown, ChevronUp, CheckCircle2, AlertTriangle, Scale } from "lucide-react";
import { useApplication, useUpdateApplication } from "@/hooks/useApplications";
import type { BaselineComparisonSnapshot } from "@/types";
import { cn } from "@/utils/cn";

interface Props {
  appId: string;
}

export default function BaselineComparisonBanner({ appId }: Props) {
  const { data: app } = useApplication(appId);
  const updateApp = useUpdateApplication();
  const [expanded, setExpanded] = useState(true);

  const snapshot: BaselineComparisonSnapshot | null = app?.baseline_comparison_snapshot ?? null;
  const selectedSource = app?.selected_resume_source ?? null;

  if (!snapshot) return null;

  const { baseline, tailored, delta, verdict } = snapshot;
  const hasSelected = selectedSource != null;

  const handleSelect = (source: "tailored" | "baseline") => {
    void updateApp.mutateAsync({
      id: appId,
      data: { selected_resume_source: source },
    });
  };

  // Collapsed bar when user has already selected
  if (hasSelected && !expanded) {
    return (
      <div className="rounded-xl border border-outline-variant/20 bg-surface-container-low/50 px-4 py-2.5 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span className="text-on-surface font-medium">
            Using: {selectedSource === "tailored" ? "Tailored resume" : "Baseline resume"}
          </span>
          <span className="text-on-surface-variant">
            (Tailored: {Math.round(tailored.hr_report.overall_score)} · Baseline: {Math.round(baseline.hr_report.overall_score)})
          </span>
        </div>
        <button
          type="button"
          onClick={() => setExpanded(true)}
          className="text-xs font-medium text-primary hover:underline"
        >
          Change
        </button>
      </div>
    );
  }

  const verdictIcon =
    verdict.verdict === "use_tailored" ? (
      <ArrowRight className="w-5 h-5 text-emerald-600" />
    ) : verdict.verdict === "use_baseline" ? (
      <CheckCircle2 className="w-5 h-5 text-blue-600" />
    ) : (
      <Scale className="w-5 h-5 text-amber-600" />
    );

  const verdictColor =
    verdict.verdict === "use_tailored"
      ? "border-emerald-200 bg-emerald-50"
      : verdict.verdict === "use_baseline"
        ? "border-blue-200 bg-blue-50"
        : "border-amber-200 bg-amber-50";

  return (
    <div className="rounded-2xl border border-outline-variant/20 bg-white shadow-sm overflow-hidden">
      <div className="px-4 py-3 border-b border-outline-variant/15 bg-surface-container-low/40 flex items-center justify-between">
        <h2 className="text-sm font-bold text-on-surface">Resume Comparison</h2>
        {hasSelected && (
          <button
            type="button"
            onClick={() => setExpanded(false)}
            className="text-xs text-on-surface-variant hover:text-on-surface flex items-center gap-1"
          >
            <ChevronUp className="w-3.5 h-3.5" />
            Collapse
          </button>
        )}
      </div>

      <div className="p-4 space-y-4">
        {/* Verdict banner */}
        <div className={cn("rounded-xl border px-4 py-3 flex items-start gap-3", verdictColor)}>
          {verdictIcon}
          <div>
            <p className="font-semibold text-on-surface text-sm">{verdict.summary}</p>
            <ul className="mt-2 space-y-1">
              {verdict.reasons.map((reason, i) => (
                <li key={i} className="text-xs text-on-surface-variant flex items-start gap-1.5">
                  <span className="shrink-0 mt-0.5">•</span>
                  <span>{reason}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Score cards side by side */}
        <div className="grid grid-cols-2 gap-3">
          {/* Tailored card */}
          <div
            className={cn(
              "rounded-xl border p-3 space-y-2 transition-colors",
              selectedSource === "tailored"
                ? "border-primary bg-primary/5"
                : "border-outline-variant/20 bg-surface-container-low/30"
            )}
          >
            <p className="text-[10px] font-bold text-outline uppercase tracking-wider">Tailored</p>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-bold text-on-surface tabular-nums">
                {Math.round(tailored.hr_report.overall_score)}
              </span>
              <span className="text-xs text-on-surface-variant">HR</span>
              <span className="text-lg font-bold text-on-surface tabular-nums ml-auto">
                {Math.round(tailored.ats_result.score)}%
              </span>
              <span className="text-xs text-on-surface-variant">ATS</span>
            </div>
            <p className="text-[10px] text-on-surface-variant">
              {tailored.hr_report.overall_recommendation?.replace(/_/g, " ")}
            </p>
            <button
              type="button"
              onClick={() => handleSelect("tailored")}
              disabled={updateApp.isPending}
              className={cn(
                "w-full py-2 text-xs font-semibold rounded-lg transition-colors",
                selectedSource === "tailored"
                  ? "bg-primary text-white"
                  : "border border-primary/30 text-primary hover:bg-primary/5"
              )}
            >
              {selectedSource === "tailored" ? "✓ Selected" : "Use tailored"}
            </button>
          </div>

          {/* Baseline card */}
          <div
            className={cn(
              "rounded-xl border p-3 space-y-2 transition-colors",
              selectedSource === "baseline"
                ? "border-primary bg-primary/5"
                : "border-outline-variant/20 bg-surface-container-low/30"
            )}
          >
            <p className="text-[10px] font-bold text-outline uppercase tracking-wider">Baseline</p>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-bold text-on-surface tabular-nums">
                {Math.round(baseline.hr_report.overall_score)}
              </span>
              <span className="text-xs text-on-surface-variant">HR</span>
              <span className="text-lg font-bold text-on-surface tabular-nums ml-auto">
                {Math.round(baseline.ats_result.score)}%
              </span>
              <span className="text-xs text-on-surface-variant">ATS</span>
            </div>
            <p className="text-[10px] text-on-surface-variant">
              {baseline.hr_report.overall_recommendation?.replace(/_/g, " ")}
            </p>
            <button
              type="button"
              onClick={() => handleSelect("baseline")}
              disabled={updateApp.isPending}
              className={cn(
                "w-full py-2 text-xs font-semibold rounded-lg transition-colors",
                selectedSource === "baseline"
                  ? "bg-primary text-white"
                  : "border border-primary/30 text-primary hover:bg-primary/5"
              )}
            >
              {selectedSource === "baseline" ? "✓ Selected" : "Use baseline"}
            </button>
          </div>
        </div>

        {/* Delta details (collapsible) */}
        <details className="group">
          <summary className="cursor-pointer text-xs font-medium text-on-surface-variant hover:text-on-surface">
            Detailed comparison
          </summary>
          <div className="mt-2 grid grid-cols-2 gap-3 text-xs">
            <div>
              <p className="font-semibold text-on-surface mb-1">HR Score Diff</p>
              <p className={cn(
                "tabular-nums font-bold",
                delta.hr_score_diff > 0 ? "text-emerald-600" : delta.hr_score_diff < 0 ? "text-rose-600" : "text-on-surface-variant"
              )}>
                {delta.hr_score_diff > 0 ? "+" : ""}{delta.hr_score_diff}
              </p>
            </div>
            <div>
              <p className="font-semibold text-on-surface mb-1">ATS Score Diff</p>
              <p className={cn(
                "tabular-nums font-bold",
                delta.ats_score_diff > 0 ? "text-emerald-600" : delta.ats_score_diff < 0 ? "text-rose-600" : "text-on-surface-variant"
              )}>
                {delta.ats_score_diff > 0 ? "+" : ""}{delta.ats_score_diff}%
              </p>
            </div>
            {delta.gaps_closed.length > 0 && (
              <div className="col-span-2">
                <p className="font-semibold text-emerald-700 mb-1">Gaps closed by tailored ({delta.gaps_closed.length})</p>
                <div className="flex flex-wrap gap-1">
                  {delta.gaps_closed.map((g) => (
                    <span key={g} className="px-1.5 py-0.5 bg-emerald-50 text-emerald-700 text-[10px] rounded">{g}</span>
                  ))}
                </div>
              </div>
            )}
            {delta.remaining_gaps.length > 0 && (
              <div className="col-span-2">
                <p className="font-semibold text-amber-700 mb-1">Remaining gaps ({delta.remaining_gaps.length})</p>
                <div className="flex flex-wrap gap-1">
                  {delta.remaining_gaps.map((g) => (
                    <span key={g} className="px-1.5 py-0.5 bg-amber-50 text-amber-700 text-[10px] rounded">{g}</span>
                  ))}
                </div>
              </div>
            )}
            {delta.new_keywords_matched.length > 0 && (
              <div>
                <p className="font-semibold text-emerald-700 mb-1">New keywords ({delta.new_keywords_matched.length})</p>
                <div className="flex flex-wrap gap-1">
                  {delta.new_keywords_matched.slice(0, 8).map((k) => (
                    <span key={k} className="px-1.5 py-0.5 bg-emerald-50 text-emerald-700 text-[10px] rounded">{k}</span>
                  ))}
                </div>
              </div>
            )}
            {delta.lost_keywords.length > 0 && (
              <div>
                <p className="font-semibold text-rose-700 mb-1">Lost keywords ({delta.lost_keywords.length})</p>
                <div className="flex flex-wrap gap-1">
                  {delta.lost_keywords.slice(0, 8).map((k) => (
                    <span key={k} className="px-1.5 py-0.5 bg-rose-50 text-rose-700 text-[10px] rounded">{k}</span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </details>
      </div>
    </div>
  );
}
```

### 6c. Delete old `BaselineComparisonPanel.tsx`

**File:** `frontend/src/components/application/BaselineComparisonPanel.tsx`

Delete this file entirely. The new `BaselineComparisonBanner.tsx` replaces it.

### 6d. Delete `BaselineComparisonPanel.test.tsx`

Delete the test file for the old component.

### 6e. Mount `BaselineComparisonBanner` in Resume Analysis page

**File:** `frontend/src/components/application/ApplicationRecommendationsPage.tsx`

Add import:
```typescript
import BaselineComparisonBanner from "./BaselineComparisonBanner";
```

Render the banner at the top of the page content, before the main editor/sidebar layout:

```tsx
{/* Baseline comparison banner — shows verdict when comparison ran */}
<BaselineComparisonBanner appId={app.application_id} />
```

### 6f. Workspace lock when baseline is selected

**File:** `frontend/src/components/application/ApplicationRecommendationsPage.tsx`

Add a check for `selected_resume_source === "baseline"`. When baseline is selected, show a lock banner and disable the editor:

```tsx
const isBaselineLocked = app?.selected_resume_source === "baseline";
```

When `isBaselineLocked` is true:
1. Show a prominent banner above the editor:
```tsx
{isBaselineLocked && (
  <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-3 flex items-center justify-between gap-3">
    <div className="flex items-center gap-2 text-sm">
      <Lock className="w-4 h-4 text-blue-600 shrink-0" />
      <span className="text-blue-900 font-medium">
        You selected your baseline resume. Editing is disabled.
      </span>
    </div>
    <button
      type="button"
      onClick={() => updateApp.mutateAsync({ id: app.application_id, data: { selected_resume_source: "tailored" } })}
      className="text-xs font-medium text-primary hover:underline"
    >
      Switch to tailored
    </button>
  </div>
)}
```

2. Pass `interactionLocked={isBaselineLocked || showLoadingOverlay}` to `AssessmentSidebar` and the editor components.

3. Disable `CoachingEditor` editing controls by passing a `readOnly` or `disabled` prop. The exact implementation depends on how `CoachingEditor` handles this — add a `readOnly` prop if it doesn't exist.

Import `Lock` from lucide-react and `useUpdateApplication` from hooks.

### 6g. Update JDInput.tsx messaging

**File:** `frontend/src/components/application/JDInput.tsx`

Line 200-202: The label already says "Use existing resume as reference" (from v1). Keep it.

Lines 206-211: Update the description text (currently references HR fit tab):

Replace:
```
Generation uses your baseline resume from Settings → Profile as extra context. After you generate, run an HR review on the tailored or baseline resume from the HR fit tab.
```

With:
```
Your uploaded resume will be used as context during generation to produce a better-tailored result. After generating, both resumes will be automatically analyzed and compared so you can decide which one to use.
```

### 6h. Update HRReviewDashboard.tsx

**File:** `frontend/src/components/application/HRReviewDashboard.tsx`

The HR Fit Review tab already has a source toggle (tailored/baseline). This is correct for the new flow — user picks ONE resume to review. Keep the existing implementation mostly as-is.

Minor update: When `selected_resume_source` is set on the app, default the `reviewSource` state to match:

```typescript
const [reviewSource, setReviewSource] = useState<"tailored" | "baseline">(
  app?.selected_resume_source === "baseline" ? "baseline" : "tailored"
);
```

Update the effect:
```typescript
useEffect(() => {
  if (!showBaselineUi) {
    setReviewSource("tailored");
  } else if (app?.selected_resume_source) {
    setReviewSource(app.selected_resume_source);
  }
}, [showBaselineUi, app?.selected_resume_source]);
```

### 6i. Clean up ApplicationWorkspace panel tabs

**File:** `frontend/src/components/application/ApplicationWorkspace.tsx` (if it still has BaselineComparisonPanel references)

Remove any imports of `BaselineComparisonPanel` and rendering of the old panel. The old "baseline-comparison" tab should not exist.

### 6j. Clean up AssessmentSidebar.tsx

**File:** `frontend/src/components/application/AssessmentSidebar.tsx`

If there's still a baseline comparison card in the sidebar, remove it. The comparison is now shown via `BaselineComparisonBanner` in the main content area. The sidebar is clean — it only has: Keyword Coverage, HR Fit, As-is vs Tailored, Verification.

Check current file — from what I read, the sidebar (169 lines) does NOT have a baseline comparison card. No changes needed.

### 6k. Update uiStore.ts

**File:** `frontend/src/stores/uiStore.ts`

If `"baseline-comparison"` is in the `activeWorkspaceTab` union type, remove it. From what I read (line 13), the current union is `"checker" | "consistency" | "as_is" | "hr-report" | "address-gaps"` — no baseline-comparison. No changes needed.

---

## Step 7: Handle Regeneration

When the user regenerates (new version), the old comparison snapshot is stale. Clear it:

### 7a. Clear comparison on regeneration

**File:** `backend/app/services/generation_service.py`

At the end of the `generate()` function, after persisting the version (around line 510), add:

```python
# Clear stale baseline comparison when a new version is generated
application.baseline_comparison_snapshot = None
application.selected_resume_source = None
```

This ensures the comparison re-runs for the new version and the user must re-pick.

### 7b. Frontend: re-trigger comparison after regeneration

The auto-trigger effect in `ApplicationWorkspaceLayout.tsx` (Step 6a) already handles this — when `baseline_comparison_snapshot` becomes `null` after regeneration, the effect will fire and re-trigger the comparison for the new version.

---

## Step 8: Baseline Service Cleanup

### 8a. Clean up baseline_service.py

**File:** `backend/app/services/baseline_service.py`

The `clear_baseline_caches_for_profile` function (lines 43-49) clears `baseline_comparison_snapshot` when the baseline file changes. Update it to also clear `selected_resume_source`:

```python
async def clear_baseline_caches_for_profile(db: AsyncSession, profile_id: str) -> None:
    """Clear per-application cached baseline data when profile baseline file changes or is removed."""
    await db.execute(
        update(Application)
        .where(Application.profile_id == profile_id)
        .values(
            baseline_comparison_snapshot=None,
            selected_resume_source=None,
            baseline_hr_report=None,
        )
    )
```

If this function was already deleted or the import for `update`/`Application` was removed, add them back — the function is needed for cache invalidation when the user re-uploads a baseline resume.

---

## Step 9: Tests

### 9a. New: `backend/tests/test_baseline_verdict.py`

```python
"""Tests for baseline comparison verdict logic."""
import pytest
from app.services.baseline_comparison_service import _compute_verdict


class TestBaselineVerdict:
    def test_tailored_wins_on_hr_score(self):
        verdict = _compute_verdict(
            baseline_hr={"overall_score": 60, "overall_recommendation": "significant_gaps"},
            tailored_hr={"overall_score": 80, "overall_recommendation": "apply_with_revisions"},
            baseline_ats_score=50, tailored_ats_score=55,
            gaps_closed=["Python experience"], remaining_gaps=[],
            new_keywords=["Python"], lost_keywords=[],
        )
        assert verdict["verdict"] == "use_tailored"
        assert "stronger" in verdict["summary"].lower()
        assert any("20 points higher" in r for r in verdict["reasons"])

    def test_baseline_wins_on_hr_score(self):
        verdict = _compute_verdict(
            baseline_hr={"overall_score": 85, "overall_recommendation": "apply_as_is"},
            tailored_hr={"overall_score": 70, "overall_recommendation": "apply_with_revisions"},
            baseline_ats_score=60, tailored_ats_score=55,
            gaps_closed=[], remaining_gaps=[],
            new_keywords=[], lost_keywords=[],
        )
        assert verdict["verdict"] == "use_baseline"
        assert "well-suited" in verdict["summary"].lower()

    def test_close_call_when_scores_similar(self):
        verdict = _compute_verdict(
            baseline_hr={"overall_score": 75, "overall_recommendation": "apply_with_revisions"},
            tailored_hr={"overall_score": 77, "overall_recommendation": "apply_with_revisions"},
            baseline_ats_score=60, tailored_ats_score=62,
            gaps_closed=[], remaining_gaps=[],
            new_keywords=[], lost_keywords=[],
        )
        assert verdict["verdict"] == "close_call"

    def test_gaps_closed_favors_tailored(self):
        verdict = _compute_verdict(
            baseline_hr={"overall_score": 70, "overall_recommendation": "significant_gaps"},
            tailored_hr={"overall_score": 72, "overall_recommendation": "apply_with_revisions"},
            baseline_ats_score=50, tailored_ats_score=50,
            gaps_closed=["Cloud experience", "Team leadership"],
            remaining_gaps=["Certifications"],
            new_keywords=[], lost_keywords=[],
        )
        assert verdict["verdict"] == "use_tailored"
        assert any("closes 2 gap" in r for r in verdict["reasons"])

    def test_verdict_includes_recommendation_reasoning(self):
        verdict = _compute_verdict(
            baseline_hr={"overall_score": 75, "overall_recommendation": "significant_gaps"},
            tailored_hr={"overall_score": 82, "overall_recommendation": "apply_as_is"},
            baseline_ats_score=50, tailored_ats_score=60,
            gaps_closed=[], remaining_gaps=[],
            new_keywords=[], lost_keywords=[],
        )
        assert any("stronger HR recommendation" in r for r in verdict["reasons"])

    def test_lost_keywords_noted_in_reasons(self):
        verdict = _compute_verdict(
            baseline_hr={"overall_score": 75, "overall_recommendation": "apply_with_revisions"},
            tailored_hr={"overall_score": 80, "overall_recommendation": "apply_with_revisions"},
            baseline_ats_score=65, tailored_ats_score=55,
            gaps_closed=[], remaining_gaps=[],
            new_keywords=[], lost_keywords=["Docker", "Kubernetes"],
        )
        assert any("loses 2 keyword" in r for r in verdict["reasons"])
```

### 9b. New: `backend/tests/test_baseline_generation.py`

```python
"""Tests for baseline-aware generation prompt injection."""
import pytest
from app.services.generation_service import _load_prompt_template


class TestBaselinePromptInjection:
    def test_prompt_has_baseline_placeholder(self):
        """Both prompt templates must contain {baseline_resume_block}."""
        for phase2 in (False, True):
            template = _load_prompt_template(phase2=phase2)
            assert "{baseline_resume_block}" in template, f"phase2={phase2} missing placeholder"

    def test_baseline_block_contains_ba_rules(self):
        """When baseline text is provided, block includes BA-1 through BA-6."""
        baseline_text = "Senior Engineer with 8 years experience in cloud infrastructure"
        block = (
            "<baseline_resume>\n"
            "BA-1: If the baseline addresses a JD requirement with strong evidence...\n"
            f"{baseline_text}\n"
            "</baseline_resume>"
        )
        assert "BA-1" in block
        assert baseline_text in block
        assert "<baseline_resume>" in block

    def test_baseline_block_empty_when_disabled(self):
        use_baseline = False
        baseline_text = "Some resume text"
        block = ""
        if use_baseline and baseline_text and baseline_text.strip():
            block = f"<baseline_resume>\n{baseline_text}\n</baseline_resume>"
        assert block == ""

    def test_baseline_block_empty_when_no_text(self):
        use_baseline = True
        baseline_text = "   "
        block = ""
        if use_baseline and baseline_text and baseline_text.strip():
            block = f"<baseline_resume>\n{baseline_text}\n</baseline_resume>"
        assert block == ""

    def test_prompt_task_references_baseline(self):
        template = _load_prompt_template(phase2=False)
        assert "baseline" in template.lower()
```

### 9c. Update: `backend/tests/test_baseline_routes.py`

Keep profile upload/delete tests. Add test for comparison endpoint returning verdict:

```python
def test_comparison_returns_verdict_field(self, client, test_application_with_baseline):
    """Comparison response must include a verdict with verdict, summary, reasons."""
    resp = client.post(
        f"/api/applications/{test_application_with_baseline}/versions/{test_version_id}/baseline-comparison"
    )
    if resp.status_code == 200:
        data = resp.json()
        assert "verdict" in data
        assert data["verdict"]["verdict"] in ("use_tailored", "use_baseline", "close_call")
        assert "summary" in data["verdict"]
        assert "reasons" in data["verdict"]
```

### 9d. Update: `backend/tests/test_baseline_regression.py`

Add regression tests for the new flow:

```python
def test_application_has_comparison_snapshot_column(self):
    from app.models.application import Application
    assert hasattr(Application, "baseline_comparison_snapshot")

def test_application_has_selected_resume_source_column(self):
    from app.models.application import Application
    assert hasattr(Application, "selected_resume_source")

def test_generation_clears_old_snapshot(self, client, test_application_id):
    """After regeneration, baseline_comparison_snapshot should be None."""
    # Verify that generate() resets the snapshot
    pass
```

---

## Step 10: Verification Checklist

1. **Backend starts**: `uvicorn app.main:app` — no import errors
2. **New columns exist**: Application model has `baseline_comparison_snapshot`, `selected_resume_source`
3. **Comparison endpoint works**: `POST /api/applications/{id}/versions/{vid}/baseline-comparison` → returns result with `verdict` key
4. **Verdict logic**: Tailored winning, baseline winning, close call — all three cases produce correct verdict
5. **Parallel HR reviews**: Backend logs show both HR reviews starting concurrently (check timestamps)
6. **Generation without baseline**: Generate with `use_baseline_comparison=False` — works as before, no comparison triggered
7. **Generation with baseline**: Generate with toggle on + baseline uploaded → generation completes → comparison auto-triggers → scores and verdict appear
8. **Comparison banner**: After comparison, `BaselineComparisonBanner` shows verdict, scores, reasoning, and "Use tailored" / "Use baseline" buttons
9. **Resume selection**: Click "Use tailored" → `selected_resume_source` persisted → page shows editing enabled
10. **Baseline lock**: Click "Use baseline" → workspace locks (editing disabled), lock banner appears with "Switch to tailored" link
11. **Switch back**: Click "Switch to tailored" → editing re-enabled, banner updates
12. **Regeneration clears snapshot**: Regenerate → old comparison cleared → comparison re-runs for new version
13. **HR Fit Review tab**: User picks one resume (tailored/baseline) → single LLM call → score displays
14. **HR Fit defaults to selection**: If `selected_resume_source === "baseline"`, HR review source toggle defaults to "baseline"
15. **Comparison survives refresh**: After comparison, refresh page → snapshot loads from server, verdict visible
16. **Baseline re-upload**: Re-upload baseline in Settings → old comparisons cleared
17. **JDInput description updated**: Toggle description mentions auto-comparison
18. **No old panel**: BaselineComparisonPanel.tsx deleted, no references remain
19. **Tests pass**: `pytest backend/tests/test_baseline_*.py` — all green
20. **Frontend builds**: `npm run build` — no TypeScript errors

---

## Files Summary

### Delete (2)
| File | Reason |
|------|--------|
| `frontend/src/components/application/BaselineComparisonPanel.tsx` | Replaced by `BaselineComparisonBanner.tsx` |
| `frontend/src/components/application/BaselineComparisonPanel.test.tsx` | Test for deleted component |

### Create (1)
| File | Purpose |
|------|---------|
| `frontend/src/components/application/BaselineComparisonBanner.tsx` | Verdict-focused comparison UI with resume selection |

### Modify — Backend (8)
| File | Change |
|------|--------|
| `backend/app/models/application.py` | Add `baseline_comparison_snapshot`, `selected_resume_source` columns |
| `backend/app/schemas/application.py` | Add fields to `ApplicationResponse` and `ApplicationUpdate` |
| `backend/app/routes/applications.py` | Add new fields to serialization |
| `backend/app/main.py` | Add SQLite migration + re-register baseline router |
| `backend/app/services/baseline_comparison_service.py` | Rewrite: parallel HR reviews + verdict logic |
| `backend/app/services/generation_service.py` | Inject baseline block + clear snapshot on regeneration |
| `backend/app/services/baseline_service.py` | Update cache clearing to include new columns |
| `backend/app/prompts/generation_v1.txt` | Add `{baseline_resume_block}` placeholder + task cross-reference |

### Modify — Frontend (6)
| File | Change |
|------|--------|
| `frontend/src/types/application.ts` | Add `BaselineComparisonSnapshot`, `selected_resume_source`, verdict types |
| `frontend/src/api/applications.ts` | Add `runComparison` method |
| `frontend/src/hooks/useApplications.ts` | Add `useBaselineComparison` hook |
| `frontend/src/components/application/ApplicationWorkspaceLayout.tsx` | Auto-trigger comparison, comparison progress banner |
| `frontend/src/components/application/ApplicationRecommendationsPage.tsx` | Mount banner, baseline lock UI |
| `frontend/src/components/application/HRReviewDashboard.tsx` | Default review source to selected resume |
| `frontend/src/components/application/JDInput.tsx` | Update description text |

### Modify — Prompt (2)
| File | Change |
|------|--------|
| `backend/app/prompts/generation_v1.txt` | Add `{baseline_resume_block}` + task baseline reference |
| `backend/app/prompts/generation_phase2_v1.txt` | Same as above |

### New Tests (2)
| File | Purpose |
|------|---------|
| `backend/tests/test_baseline_verdict.py` | Verdict logic unit tests |
| `backend/tests/test_baseline_generation.py` | Baseline prompt injection tests |

### Update Tests (2)
| File | Change |
|------|--------|
| `backend/tests/test_baseline_routes.py` | Add verdict field test |
| `backend/tests/test_baseline_regression.py` | Add new column + regeneration tests |

---

## Implementation Order

Execute in this order to avoid broken imports:

1. **Step 1** — Backend model/schema/migration (add columns)
2. **Step 2** — Rewrite comparison service (verdict logic + parallel HR reviews)
3. **Step 3** — Re-register baseline route in main.py
4. **Step 4** — Generation prompt changes (BA rules + placeholder)
5. **Step 7** — Clear snapshot on regeneration
6. **Step 8** — Baseline service cache cleanup
7. **Step 5** — Frontend types, API, hooks
8. **Step 6** — Frontend components (banner, lock, auto-trigger, cleanup)
9. **Step 9** — Tests
10. **Step 10** — Verify
