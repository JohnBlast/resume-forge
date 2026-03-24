"""Baseline comparison — ATS + resume stats + JD requirement coverage + suitability LLM."""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.scoring.ats_scorer import ATSResult, compute_score
from app.providers.factory import get_provider
from app.services.application_service import get_application
from app.services.baseline_service import profile_has_baseline_resume
from app.services.llm_usage_service import record_llm_call
from app.services.model_config_service import get_effective_config
from app.services.profile_service import get_profile
from app.services.version_service import get_version

log = logging.getLogger("resumeforge.baseline_comparison")

_PLAIN_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")


def _strip_html(html: str) -> str:
    return _PLAIN_TAG_RE.sub("", html or "").strip()

_SCORE_MARGIN = 5


def _resume_stats(text: str) -> dict:
    t = text or ""
    words = len(t.split())
    return {
        "word_count": words,
        "char_count": len(t),
        "line_count": t.count("\n") + (1 if t.strip() else 0),
    }


def _significant_tokens(text: str) -> list[str]:
    return [x for x in re.split(r"[^\w]+", text.lower()) if len(x) >= 3]


def _requirement_hit(requirement: str, resume_lower: str) -> bool:
    """Heuristic: majority of significant tokens from the requirement appear in the resume."""
    toks = _significant_tokens(requirement)
    if not toks:
        return requirement.lower().strip() in resume_lower
    hits = sum(1 for t in toks if t in resume_lower)
    need = max(1, (len(toks) + 1) // 2)
    return hits >= need


def _jd_requirement_coverage(
    requirements: list[str],
    baseline_text: str,
    tailored_text: str,
) -> dict:
    bl = (baseline_text or "").lower()
    tl = (tailored_text or "").lower()
    only_tailored: list[str] = []
    only_baseline: list[str] = []
    neither: list[str] = []
    met_baseline = 0
    met_tailored = 0
    for req in requirements:
        if not req or not req.strip():
            continue
        hb = _requirement_hit(req, bl)
        ht = _requirement_hit(req, tl)
        if hb:
            met_baseline += 1
        if ht:
            met_tailored += 1
        if ht and not hb:
            only_tailored.append(req)
        elif hb and not ht:
            only_baseline.append(req)
        elif not hb and not ht:
            neither.append(req)
    cap = 25
    return {
        "total": len([r for r in requirements if r and r.strip()]),
        "met_baseline_count": met_baseline,
        "met_tailored_count": met_tailored,
        "only_tailored": only_tailored[:cap],
        "only_baseline": only_baseline[:cap],
        "neither": neither[:cap],
    }


def _ats_to_dict(ats: ATSResult) -> dict:
    return {
        "score": ats.score,
        "matched_keywords": ats.matched_keywords,
        "missing_keywords": ats.missing_keywords,
        "keyword_locations": ats.keyword_locations,
    }


def _compute_verdict_ats(
    baseline_ats_score: float,
    tailored_ats_score: float,
    new_keywords: list[str],
    lost_keywords: list[str],
    jd_only_tailored: list[str],
    jd_only_baseline: list[str],
) -> dict:
    """Recommend which resume to use using ATS + keyword/JD coverage only (no HR model)."""
    ats_diff = tailored_ats_score - baseline_ats_score
    reasons: list[str] = []

    if ats_diff > _SCORE_MARGIN:
        reasons.append(
            f"Tailored resume scores {ats_diff:.0f} points higher on ATS keyword match "
            f"({tailored_ats_score:.0f}% vs {baseline_ats_score:.0f}%)"
        )
    elif ats_diff < -_SCORE_MARGIN:
        reasons.append(
            f"Baseline resume scores {abs(ats_diff):.0f} points higher on ATS keyword match "
            f"({baseline_ats_score:.0f}% vs {tailored_ats_score:.0f}%)"
        )

    if new_keywords:
        top = ", ".join(new_keywords[:4])
        suffix = f" (+{len(new_keywords) - 4} more)" if len(new_keywords) > 4 else ""
        reasons.append(f"Tailored adds JD keyword coverage not in baseline: {top}{suffix}")

    if lost_keywords:
        top = ", ".join(lost_keywords[:4])
        reasons.append(f"Tailored drops some keywords the baseline had: {top}")

    if jd_only_tailored:
        reasons.append(
            f"Structured JD requirements: tailored better reflects {len(jd_only_tailored)} requirement(s) "
            f"the baseline did not surface as clearly"
        )
    if jd_only_baseline:
        reasons.append(
            f"Structured JD requirements: baseline still covers {len(jd_only_baseline)} requirement(s) "
            f"less visible in the tailored text"
        )

    tailored_advantage = (
        (ats_diff > _SCORE_MARGIN)
        or (len(new_keywords) > len(lost_keywords) + 1)
        or (len(jd_only_tailored) > len(jd_only_baseline))
    )
    baseline_advantage = (
        (ats_diff < -_SCORE_MARGIN)
        or (len(lost_keywords) > len(new_keywords) + 1)
        or (len(jd_only_baseline) > len(jd_only_tailored))
    )

    if tailored_advantage and not baseline_advantage:
        verdict = "use_tailored"
        summary = "The tailored resume matches this job posting more strongly on keyword and JD coverage."
    elif baseline_advantage and not tailored_advantage:
        verdict = "use_baseline"
        summary = "Your existing resume already aligns well with this job on keyword and JD coverage."
    else:
        verdict = "close_call"
        summary = "Both versions are close on ATS-style coverage — pick based on tone or interview strategy."

    if not reasons:
        reasons.append("Scores and keyword overlap are similar between both versions.")

    return {
        "verdict": verdict,
        "summary": summary,
        "reasons": reasons,
    }


def _load_comparison_prompt() -> str:
    path = Path(__file__).parent.parent / "prompts" / "comparison_suitability_v1.txt"
    return path.read_text(encoding="utf-8")


async def _run_suitability_comparison(
    db: AsyncSession,
    application_id: str,
    jd_text: str,
    extracted_requirements: dict,
    baseline_text: str,
    tailored_text: str,
) -> dict | None:
    """Single LLM call to compare both resumes from a hiring-manager perspective."""
    try:
        req_parts = []
        for key in ("explicit_requirements", "implicit_requirements", "key_skills"):
            for x in extracted_requirements.get(key) or []:
                if isinstance(x, str) and x.strip():
                    req_parts.append(x.strip())
        req_str = json.dumps(req_parts, ensure_ascii=False, indent=2) if req_parts else "[]"
        prompt = (
            _load_comparison_prompt()
            .replace("{jd_text}", (jd_text or "")[:8000])
            .replace("{extracted_requirements}", req_str)
            .replace("{baseline_text}", (baseline_text or "")[:6000])
            .replace("{tailored_text}", (tailored_text or "")[:6000])
        )
        cfg = await get_effective_config(db, "reviewer")
        provider = get_provider(cfg.get("provider", "anthropic"))
        res = await provider.complete(
            model=cfg.get("model", "claude-sonnet-4-20250514"),
            system_prompt="You output JSON only. No prose before or after.",
            user_message=prompt,
            temperature=0.1,
            max_tokens=2048,
        )
        await record_llm_call(
            db,
            application_id=application_id,
            trigger="baseline_comparison",
            provider=str(cfg.get("provider") or "anthropic"),
            model=str(cfg.get("model", "claude-sonnet-4-20250514")),
            result=res,
            system_prompt="You output JSON only. No prose before or after.",
            user_message=prompt,
        )
        content = res.get("content") or ""
        parsed = res.get("parsed")
        if not parsed and content.strip():
            try:
                start = content.find("{")
                end = content.rfind("}") + 1
                if start >= 0 and end > start:
                    parsed = json.loads(content[start:end])
            except json.JSONDecodeError:
                pass
        if not parsed or not isinstance(parsed, dict):
            log.warning("Suitability comparison: could not parse LLM response")
            return None
        v = parsed.get("verdict")
        if v not in ("use_tailored", "use_baseline", "close_call"):
            parsed["verdict"] = "close_call"
        return parsed
    except Exception as e:
        log.exception("Suitability comparison failed: %s", e)
        return None


async def run_baseline_comparison(
    db: AsyncSession,
    application_id: str,
    version_id: str,
) -> dict:
    """
    ATS scoring on baseline + tailored, resume stats, JD requirement coverage heuristic.
    Does not run HR reviewer LLM — users trigger HR fit from the HR tab.
    Persists result on Application.baseline_comparison_snapshot.
    """
    from app.models.extracted_requirements import ExtractedJDRequirements

    t0 = time.perf_counter()
    app = await get_application(db, application_id)
    if not app:
        log.warning(
            "Baseline comparison validation failed | app_id=%s | version_id=%s | reason=%s",
            application_id,
            version_id,
            "application_not_found",
        )
        raise ValueError("Application not found.")
    profile = await get_profile(db)
    has_baseline_text = bool(
        profile and getattr(profile, "baseline_extracted_text", None) and str(profile.baseline_extracted_text).strip()
    )
    log.debug(
        "Baseline comparison entry | app_id=%s | version_id=%s | use_baseline=%s | has_baseline_text=%s",
        application_id,
        version_id,
        bool(getattr(app, "use_baseline_comparison", False)),
        has_baseline_text,
    )
    if not app.use_baseline_comparison:
        log.warning(
            "Baseline comparison validation failed | app_id=%s | version_id=%s | reason=%s",
            application_id,
            version_id,
            "use_baseline_comparison_off",
        )
        raise ValueError(
            "Baseline comparison is off for this application."
        )

    if not profile_has_baseline_resume(profile):
        log.warning(
            "Baseline comparison validation failed | app_id=%s | version_id=%s | reason=%s",
            application_id,
            version_id,
            "no_baseline_resume_uploaded",
        )
        raise ValueError(
            "No baseline resume uploaded. Add one in Settings → Profile."
        )

    if not app.jd_text:
        log.warning(
            "Baseline comparison validation failed | app_id=%s | version_id=%s | reason=%s",
            application_id,
            version_id,
            "no_jd_text",
        )
        raise ValueError("No job description found. Generate a tailored resume first.")

    version = await get_version(db, application_id, version_id)
    if not version:
        log.warning(
            "Baseline comparison validation failed | app_id=%s | version_id=%s | reason=%s",
            application_id,
            version_id,
            "version_not_found",
        )
        raise ValueError("Version not found.")

    baseline_text = profile.baseline_extracted_text or ""
    jd_text = app.jd_text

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
    baseline_plain = _strip_html(baseline_text)
    tailored_plain = _strip_html(tailored_text)

    ext_result = await db.execute(
        select(ExtractedJDRequirements).where(
            ExtractedJDRequirements.application_id == application_id
        )
    )
    extracted = ext_result.scalar_one_or_none()
    req_strings: list[str] = []
    if extracted:
        for key in ("explicit_requirements", "implicit_requirements"):
            for x in getattr(extracted, key, None) or []:
                if isinstance(x, str) and x.strip():
                    req_strings.append(x.strip())

    jd_cov = _jd_requirement_coverage(req_strings, baseline_text, tailored_text)

    baseline_ats = compute_score(jd_text, baseline_text)
    tailored_ats = compute_score(jd_text, tailored_text)

    baseline_matched = set(baseline_ats.matched_keywords)
    tailored_matched = set(tailored_ats.matched_keywords)
    new_keywords = sorted(tailored_matched - baseline_matched)
    lost_keywords = sorted(baseline_matched - tailored_matched)
    shared_keywords = sorted(baseline_matched & tailored_matched)

    ats_score_diff = float(tailored_ats.score - baseline_ats.score)

    ats_verdict = _compute_verdict_ats(
        baseline_ats_score=float(baseline_ats.score),
        tailored_ats_score=float(tailored_ats.score),
        new_keywords=new_keywords,
        lost_keywords=lost_keywords,
        jd_only_tailored=jd_cov["only_tailored"],
        jd_only_baseline=jd_cov["only_baseline"],
    )

    ext_dict = {}
    if extracted:
        ext_dict = {
            "explicit_requirements": extracted.explicit_requirements or [],
            "implicit_requirements": extracted.implicit_requirements or [],
            "key_skills": getattr(extracted, "extracted_keywords", None) or extracted.key_skills or [],
        }

    suitability = await _run_suitability_comparison(
        db, application_id, jd_text, ext_dict, baseline_plain, tailored_plain
    )

    if suitability:
        verdict = {
            "verdict": suitability.get("verdict", "close_call"),
            "summary": suitability.get("overall_summary", ats_verdict["summary"]),
            "reasons": suitability.get("critical_differences", []) or ats_verdict["reasons"],
        }
        mode = "ats_and_suitability"
    else:
        verdict = ats_verdict
        mode = "ats_and_coverage"

    baseline_words = _resume_stats(baseline_text)["word_count"]
    tailored_words = _resume_stats(tailored_text)["word_count"]

    result = {
        "mode": mode,
        "baseline": {
            "ats_result": _ats_to_dict(baseline_ats),
            "resume_analysis": _resume_stats(baseline_text),
        },
        "tailored": {
            "ats_result": _ats_to_dict(tailored_ats),
            "resume_analysis": _resume_stats(tailored_text),
        },
        "delta": {
            "ats_score_diff": round(ats_score_diff, 1),
            "new_keywords_matched": new_keywords,
            "lost_keywords": lost_keywords,
            "shared_keywords": shared_keywords,
            "jd_requirements": jd_cov,
        },
        "verdict": verdict,
        "suitability": suitability,
    }

    if baseline_words > tailored_words * 1.8:
        result["length_note"] = (
            f"Baseline has {baseline_words} words vs tailored {tailored_words}. "
            "Higher baseline scores may partly reflect greater length."
        )

    app.baseline_comparison_snapshot = result

    duration_ms = (time.perf_counter() - t0) * 1000
    log.info(
        "Baseline comparison (%s) | app_id=%s | verdict=%s | baseline_ats=%d tailored_ats=%d | duration_ms=%.0f",
        mode,
        application_id,
        verdict["verdict"],
        baseline_ats.score,
        tailored_ats.score,
        duration_ms,
    )
    log.debug(
        "Baseline comparison success detail | app_id=%s | version_id=%s | new_keywords=%d | lost_keywords=%d",
        application_id,
        version_id,
        len(new_keywords),
        len(lost_keywords),
    )

    return result
