"""Combine LLM checker + NLI results per checker spec §8 matrix."""

from __future__ import annotations


def apply_combined_matrix(
    llm_results: list[dict],
    nli_results: list[dict],
    nli_thresholds_by_id: dict[str, float] | None = None,
) -> list[dict]:
    """
    Apply LLM + NLI matrix. Returns combined flags.
    llm_results: [{selected_bullet_id, status, flag_reason, rule_violated}, ...]
    nli_results: [{selected_bullet_id, entailment_score, confidence_level}, ...]
    nli_thresholds_by_id: optional per-bullet pass threshold (e.g. 0.75 with metrics, 0.65 without).
    Returns: [{selected_bullet_id, llm_status, nli_score, severity, action_required}, ...]
    Matrix (per bullet threshold T, low band T-0.2):
    - PASS + NLI >= T: Green, no flag
    - PASS + NLI in [T-0.2, T): Yellow, "Low confidence — review recommended"
    - PASS + NLI < T-0.2: Red, "Likely drift — action required"
    - FAIL + any NLI: Red, LLM flag reason
    """
    nli_by_id = {r["selected_bullet_id"]: r for r in nli_results}
    combined = []
    for llm in llm_results:
        sid = llm["selected_bullet_id"]
        nli = nli_by_id.get(sid, {})
        nli_score = nli.get("entailment_score")
        llm_status = llm.get("status", "pass")
        th = 0.65
        if nli_thresholds_by_id and sid in nli_thresholds_by_id:
            th = float(nli_thresholds_by_id[sid])
        low = max(0.35, th - 0.20)
        if llm_status == "fail":
            combined.append({
                "selected_bullet_id": sid,
                "llm_status": "fail",
                "nli_score": nli_score,
                "severity": "high",
                "action_required": True,
                "flag_reason": llm.get("flag_reason", "LLM checker failed"),
            })
        elif nli_score is not None:
            if nli_score >= th:
                # Green — no flag
                pass
            elif nli_score >= low:
                combined.append({
                    "selected_bullet_id": sid,
                    "llm_status": "pass",
                    "nli_score": nli_score,
                    "severity": "medium",
                    "action_required": False,
                    "flag_reason": "Low confidence — review recommended",
                })
            else:
                combined.append({
                    "selected_bullet_id": sid,
                    "llm_status": "pass",
                    "nli_score": nli_score,
                    "severity": "high",
                    "action_required": True,
                    "flag_reason": "Likely drift — action required",
                })
    return combined
