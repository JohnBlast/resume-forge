"""Rule-based application decision from ATS + HR — no LLM."""

from __future__ import annotations

from typing import Any, Literal

DecisionKind = Literal["apply", "apply_with_changes", "do_not_apply"]


def _gap_severity_from_hr(hr_report: dict[str, Any] | None) -> str:
    if not hr_report:
        return "unknown"
    gaps = hr_report.get("gaps") or []
    dealbreakers = sum(1 for g in gaps if isinstance(g, dict) and g.get("dealbreaker"))
    not_addr = sum(
        1
        for g in gaps
        if isinstance(g, dict) and g.get("resume_status") == "not_addressed"
    )
    if dealbreakers >= 1 or not_addr >= 4:
        return "high"
    if not_addr >= 2 or dealbreakers:
        return "medium"
    return "low"


def compute_application_decision(
    *,
    ats_final_score: float | None,
    hr_overall_score: float | None,
    hr_report: dict[str, Any] | None,
) -> tuple[DecisionKind, str]:
    """
    Deterministic rules. Requires HR report to exist for gap severity; otherwise conservative.
    """
    hr = float(hr_overall_score) if hr_overall_score is not None else None
    ats = float(ats_final_score) if ats_final_score is not None else None
    sev = _gap_severity_from_hr(hr_report)

    if hr is None:
        return (
            "apply_with_changes",
            "Run HR review first for a grounded decision.",
        )

    if sev == "high" or hr < 40:
        return (
            "do_not_apply",
            "HR fit or requirement gaps suggest fixing the resume before applying, "
            "or choosing a better-matched role.",
        )

    if hr >= 80 and (ats is None or ats >= 70) and sev == "low":
        return (
            "apply",
            "Strong HR fit and acceptable ATS alignment for this version.",
        )

    if hr >= 55:
        return (
            "apply_with_changes",
            "Viable to apply after addressing highlighted gaps or tightening keyword alignment.",
        )

    return (
        "do_not_apply",
        "Overall fit is below a confident apply threshold; revise content or target a closer match.",
    )
