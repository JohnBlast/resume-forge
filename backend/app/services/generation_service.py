"""Generation service — two-phase JD extraction + bullet selection/rewrite."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from collections import defaultdict
from pathlib import Path

log = logging.getLogger("resumeforge.generation")

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.profile import UserProfile
from app.models.application_version import ApplicationVersion
from app.models.extracted_requirements import ExtractedJDRequirements
from app.models.selected_bullet import SelectedBullet
from app.models.relevance_ranking import RelevanceRanking
from app.providers.factory import get_provider
from app.scoring.ats_scorer import compute_score_for_version
from app.scoring.relevance_scorer import compute_relevance_scores
from app.utils.tailoring import bullet_tailoring_changed
from app.services.profile_service import get_profile, PROFILE_ID
from app.services.bullet_bank_service import get_bullets
from app.services.skills_bank_service import get_skills
from app.services.few_shot_service import get_examples
from app.services.model_config_service import get_effective_config
from app.services.jd_extraction_service import extract_and_persist_jd_requirements
from app.services.llm_usage_service import record_llm_call


def _load_phase2_prompt_template() -> str:
    """Tailoring-only prompt (JD requirements come from prior extraction step)."""
    path = Path(__file__).parent.parent / "prompts" / "generation_phase2_v1.txt"
    return path.read_text(encoding="utf-8")


def _jd_hash(jd_text: str) -> str:
    """Hash JD text for cache invalidation."""
    return hashlib.sha256((jd_text or "").encode()).hexdigest()[:32]


def _preserve_threshold_rule(threshold: int | None) -> str:
    """QS-8 text injected into generation prompt when threshold is enabled."""
    if threshold is None:
        return ""
    return (
        f"\nQS-8: If a bullet's relevance_score is >= {threshold}, do NOT change the wording — "
        "keep original_text as-is. Set rewritten_text = that same text but with <strong>...</strong> "
        "on 2–3 key phrases (metrics, product names, action verbs) per QS-9. These bullets already "
        "match the JD; add bold only to enhance impact.\n"
    )


def _escape_xml_baseline(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _estimate_baseline_bullet_count(baseline_text: str) -> int:
    """Estimate number of experience bullets in baseline (for prompt hint)."""
    if not (baseline_text or "").strip():
        return 0
    text = baseline_text.strip()
    count = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(("-", "•", "*")) or (len(line) > 20 and line[0].isupper() and line.rstrip(".").endswith(".")):
            count += 1
    return min(count, 60)


def _build_baseline_resume_block(application: Application, profile: UserProfile) -> str:
    """Inject <baseline_resume> when profile baseline text exists (independent of app comparison toggle)."""
    baseline_text = (getattr(profile, "baseline_extracted_text", None) or "").strip()
    if not baseline_text:
        return ""
    escaped = _escape_xml_baseline(baseline_text)
    return (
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
        'no bank bullet covers this."\n'
        "BA-7: SUITABILITY FOCUS — When the baseline addresses a requirement through real project "
        "experience (even if poorly worded), and the bank has no equivalent experience, preserve "
        "that coverage by selecting the closest bank bullet. Flag in warnings if coverage would drop.\n"
        "BA-8: NARRATIVE COHERENCE — The tailored resume must tell a story at least as compelling "
        "as the baseline's career narrative. If the baseline shows a clear progression (IC → Lead → "
        "Manager), the tailored version must preserve or strengthen that thread.\n\n"
        f"{escaped}\n"
        "</baseline_resume>"
    )


def _apply_bullet_preserve_threshold(
    selected_data: list[dict],
    bullet_ids: dict,
    threshold: int | None,
) -> None:
    """Mark preserved bullets; keep LLM's rewritten_text (with bold) — do not overwrite with plain orig."""
    for sb in selected_data:
        src_id = sb.get("source_bullet_id")
        src = bullet_ids.get(src_id) if src_id else None
        bank_text = (src.bullet_text if src else "") or ""
        orig = (sb.get("original_text") or bank_text).strip() or bank_text
        score = sb.get("relevance_score")
        if score is None:
            score = 0
        if src_id not in bullet_ids:
            sb["preserved"] = False
            continue
        preserved = bool(threshold is not None and score >= threshold)
        if preserved:
            sb["original_text"] = orig
            # Keep LLM's rewritten_text (includes bold per QS-8/QS-9); fallback to orig if missing
            if not (sb.get("rewritten_text") or "").strip():
                sb["rewritten_text"] = orig
        sb["preserved"] = preserved


_PLAIN_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")


def _normalize_competencies(raw: list) -> list[dict]:
    """Normalize LLM competencies to [{category, skills, omitted}]. Handles malformed output."""
    if not isinstance(raw, list):
        return []
    result: list[dict] = []
    string_skills: list[str] = []
    for item in raw:
        if isinstance(item, dict):
            skills = item.get("skills")
            if skills is None:
                continue
            if isinstance(skills, str):
                skills = [s.strip() for s in skills.split(",") if s.strip()] if skills else []
            elif not isinstance(skills, list):
                skills = []
            else:
                skills = [str(s).strip() for s in skills if s]
            result.append({
                "category": str(item.get("category") or "Skills").strip() or "Skills",
                "skills": skills,
                "omitted": bool(item.get("omitted", False)),
            })
        elif isinstance(item, str) and item.strip():
            string_skills.append(item.strip())
    if string_skills:
        result.append({"category": "Skills", "skills": string_skills, "omitted": False})
    return result


def _build_ats_sections_from_parsed(parsed: dict, selected_data: list[dict]) -> dict[str, str]:
    """Section texts for weighted semantic ATS (generation path — no ORM version yet)."""
    summary = (parsed.get("summary") or "").strip()
    n = len(selected_data)
    mid = max(1, (n + 1) // 2) if n else 0
    recent = " ".join((sb.get("rewritten_text") or "") for sb in selected_data[:mid])
    older = " ".join((sb.get("rewritten_text") or "") for sb in selected_data[mid:])
    skills_parts: list[str] = []
    for comp in parsed.get("competencies") or []:
        if isinstance(comp, dict) and not comp.get("omitted"):
            skills_parts.extend(comp.get("skills") or [])
    return {
        "summary": summary,
        "recent_bullets": recent.strip(),
        "older_bullets": older.strip(),
        "skills": " ".join(skills_parts),
    }


def _plain_one_liner(html: str, max_len: int = 200) -> str:
    t = _PLAIN_TAG_RE.sub("", html or "")
    return " ".join(t.split())[:max_len]


def _normalize_for_dedup(html: str) -> str:
    """Strip HTML and normalize for duplicate detection."""
    t = _PLAIN_TAG_RE.sub("", html or "")
    return " ".join(t.lower().split())


def _jaccard_similarity(a: str, b: str) -> float:
    """Word-level Jaccard similarity (words > 3 chars). Returns 0–1."""
    words_a = {w for w in a.split() if len(w) > 3}
    words_b = {w for w in b.split() if len(w) > 3}
    if not words_a or not words_b:
        return 0.0
    inter = len(words_a & words_b)
    union = len(words_a | words_b)
    return inter / union if union else 0.0


def _resolve_canonical_bullet_id(raw: object, bullet_ids: dict) -> str | None:
    """Map LLM-returned id to a real bank bullet_id (exact, strip, suffix, case)."""
    if raw is None:
        return None
    sid = str(raw).strip()
    if not sid:
        return None
    if sid in bullet_ids:
        return sid
    sid_lower = sid.lower()
    for bid in bullet_ids:
        if bid.lower() == sid_lower:
            return bid
        if bid.endswith(sid) or sid.endswith(bid):
            return bid
    return None


def _fallback_selected_rows_from_algo(
    bullets: list,
    algo_preview: list[dict],
    bullet_ids: dict,
    page_limit: int,
) -> list[dict]:
    """When the LLM returns no valid selections, pick non-early-career bullets by algorithmic JD relevance."""
    max_n = min(max(page_limit * 6, 6), 48)
    sorted_r = sorted(
        algo_preview,
        key=lambda r: float(r.get("relevance_score") or 0),
        reverse=True,
    )
    out: list[dict] = []
    seen: set[str] = set()
    for r in sorted_r:
        bid = r.get("bullet_id")
        if not bid or bid in seen:
            continue
        src = bullet_ids.get(bid)
        if not src:
            continue
        if getattr(src, "early_career", False):
            continue
        score = int(round(float(r.get("relevance_score") or 0)))
        out.append(
            {
                "source_bullet_id": bid,
                "role_company": src.company,
                "role_title": src.job_title,
                "role_city": getattr(src, "city", None),
                "role_country": getattr(src, "country", None),
                "role_product": getattr(src, "product", None),
                "original_text": src.bullet_text,
                "rewritten_text": src.bullet_text or "",
                "display_mode": "expanded",
                "relevance_score": score,
                "matched_jd_requirements": [],
                "preserved": False,
            }
        )
        seen.add(bid)
        if len(out) >= max_n:
            break
    return out


def _load_fallback_rewrite_template() -> str:
    """Load prompt for fallback bullet JD rewrite."""
    path = Path(__file__).parent.parent / "prompts" / "fallback_rewrite_v1.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


async def _rewrite_fallback_bullets_for_jd(
    selected_data: list[dict],
    jd_text: str,
    bullet_ids: dict,
    db: AsyncSession,
    application_id: str,
) -> None:
    """
    Rewrite fallback-selected bullets for JD alignment via LLM. Updates rewritten_text in place.
    On parse failure or error, leaves rewritten_text as original_text (no regression).
    """
    if not selected_data or not jd_text or not bullet_ids:
        return
    template = _load_fallback_rewrite_template()
    if not template:
        return
    bullets_for_prompt = []
    for sb in selected_data:
        bid = sb.get("source_bullet_id")
        if bid not in bullet_ids:
            continue
        orig = (sb.get("original_text") or sb.get("rewritten_text") or "").strip()
        if not orig:
            continue
        bullets_for_prompt.append({"source_bullet_id": bid, "original_text": orig})
    if not bullets_for_prompt:
        return
    bullets_json = json.dumps(bullets_for_prompt, ensure_ascii=False, indent=2)
    prompt = template.replace("{jd_text}", (jd_text or "")[:6000])
    prompt = prompt.replace("{bullets_json}", bullets_json)
    cfg = await get_effective_config(db, "bullet_improvement")
    provider = get_provider(cfg.get("provider"))
    model = str(cfg.get("model", "claude-sonnet-4-20250514"))
    try:
        result = await provider.complete(
            model=model,
            system_prompt="You are a resume bullet improver. Return ONLY valid JSON.",
            user_message=prompt,
            temperature=float(cfg.get("temperature", 0.3)),
            max_tokens=int(cfg.get("max_tokens", 2048)),
        )
        await record_llm_call(
            db,
            application_id=application_id,
            trigger="fallback_rewrite",
            provider=str(cfg.get("provider", "anthropic")),
            model=model,
            result=result,
            system_prompt="You are a resume bullet improver. Return ONLY valid JSON.",
            user_message=prompt,
        )
        parsed = result.get("parsed")
        rewrites = None
        if isinstance(parsed, dict) and "rewrites" in parsed:
            rewrites = parsed.get("rewrites")
        if not isinstance(rewrites, list) or len(rewrites) < 1:
            log.warning("Fallback rewrite parse failed or empty rewrites, keeping originals")
            return
        by_id = {str(r.get("source_bullet_id")): r for r in rewrites if r.get("source_bullet_id")}
        for sb in selected_data:
            bid = sb.get("source_bullet_id")
            rw = by_id.get(str(bid)) if bid else None
            if rw and isinstance(rw.get("rewritten_text"), str) and rw["rewritten_text"].strip():
                sb["rewritten_text"] = rw["rewritten_text"].strip()
        log.info(
            "Fallback rewrite applied | app_id=%s | bullets_rewritten=%d",
            application_id,
            len(by_id),
        )
    except Exception as e:
        log.warning("Fallback rewrite LLM failed, keeping originals | app_id=%s | error=%s", application_id, e)


def _dedup_selected_bullets(selected: list[dict], threshold: float = 0.6) -> list[dict]:
    """Remove bullets with >threshold text overlap, keeping higher-scored ones."""
    seen_texts: list[str] = []
    result: list[dict] = []
    for bullet in sorted(selected, key=lambda b: float(b.get("relevance_score") or 0), reverse=True):
        text = _normalize_for_dedup(bullet.get("rewritten_text", ""))
        is_dup = any(_jaccard_similarity(text, seen) > threshold for seen in seen_texts)
        if not is_dup:
            result.append(bullet)
            seen_texts.append(text)
        else:
            log.info(
                "Dedup: dropped near-duplicate bullet source_bullet_id=%s",
                bullet.get("source_bullet_id"),
            )
    return result


def _ensure_early_career_roles_represented(
    selected_data: list[dict],
    bank_bullets: list,
    parsed: dict,
) -> None:
    """If the model omitted every bullet from an early-career role, add one (condensed).

    Early roles are often low JD match; the prompt also ties selection to matched requirements,
    so the LLM may skip them entirely. The UI expects at least one bullet per flagged role.
    """
    if not bank_bullets:
        return
    bullet_by_id = {b.bullet_id: b for b in bank_bullets}
    rankings_map = parsed.get("_algo_rank_map") or {
        str(r.get("bullet_id")): float(r.get("relevance_score") or 0)
        for r in (parsed.get("relevance_rankings") or [])
        if r.get("bullet_id")
    }
    selected_ids = {sb.get("source_bullet_id") for sb in selected_data if sb.get("source_bullet_id")}

    by_role: dict[tuple[str, str], list] = defaultdict(list)
    for b in bank_bullets:
        by_role[(b.company, b.job_title)].append(b)

    role_modes: dict = parsed.setdefault("role_display_modes", {})
    condensed_lines: dict = parsed.setdefault("condensed_lines", {})

    for (company, title), role_bullets in by_role.items():
        if not any(getattr(b, "early_career", False) for b in role_bullets):
            continue
        has_selected = False
        for bid in selected_ids:
            src = bullet_by_id.get(bid)
            if src and (src.company, src.job_title) == (company, title):
                has_selected = True
                break
        if has_selected:
            continue
        best = max(role_bullets, key=lambda b: rankings_map.get(b.bullet_id, 0.0))
        preview = _plain_one_liner(best.bullet_text or "")
        clause = f"{title}, {company}: {preview}".strip() if preview else f"{title} at {company}."
        selected_data.append(
            {
                "source_bullet_id": best.bullet_id,
                "role_company": company,
                "role_title": title,
                "role_city": getattr(best, "city", None),
                "role_country": getattr(best, "country", None),
                "role_product": getattr(best, "product", None),
                "original_text": best.bullet_text,
                "rewritten_text": best.bullet_text,
                "display_mode": "condensed",
                "relevance_score": rankings_map.get(best.bullet_id, 0),
                "matched_jd_requirements": [],
                "preserved": False,
            }
        )
        selected_ids.add(best.bullet_id)
        role_modes.setdefault(company, "condensed")
        if company not in condensed_lines or not str(condensed_lines.get(company, "")).strip():
            condensed_lines[company] = clause[:500]
        log.info(
            "Injected early-career placeholder bullet | company=%s title=%s bullet_id=%s",
            company,
            title,
            best.bullet_id,
        )


def _build_bullet_bank_xml(bullets: list) -> str:
    """Build <bullet_bank> XML from bullet list. Group by company, then by position (title+dates).
    Positions ordered by end date (most recent first) to support promotions and role progression."""
    from app.utils.date_utils import position_sort_key
    grouped: dict[tuple[str, str], list] = defaultdict(list)
    for b in bullets:
        key = (b.company, b.job_title)
        grouped[key].append(b)
    roles = []
    for (company, title), role_bullets in grouped.items():
        first = role_bullets[0]
        dr = f"{first.date_range_start or ''} – {first.date_range_end or ''}".strip(" –")
        y, m = position_sort_key(
            getattr(first, "start_month", None),
            getattr(first, "start_year", None),
            getattr(first, "end_month", None),
            getattr(first, "end_year", None),
            dr,
        )
        early_role = any(getattr(b, "early_career", False) for b in role_bullets)
        roles.append((company, title, role_bullets, dr, early_role, (y, m)))
    roles.sort(key=lambda r: (r[0].lower(), -(r[5][0] * 100 + r[5][1]), r[1].lower()))
    parts = []
    for company, title, role_bullets, date_range, early, _ in roles:
        early_str = "true" if early else "false"
        city = getattr(role_bullets[0], "city", "") or ""
        country = getattr(role_bullets[0], "country", "") or ""
        product = getattr(role_bullets[0], "product", "") or ""
        parts.append(f'<role company="{company}" title="{title}" dates="{date_range}" early_career="{early_str}" city="{city}" country="{country}" product="{product}">')
        for bullet in role_bullets:
            text = bullet.bullet_text.replace("<", "&lt;").replace(">", "&gt;")
            parts.append(f'  <bullet id="{bullet.bullet_id}">{text}</bullet>')
        parts.append("</role>")
    return "\n".join(parts)


def _build_skills_bank_xml(skills: list) -> str:
    """Build <skills_bank> XML grouped by category."""
    from collections import defaultdict
    by_cat: dict[str, list[str]] = defaultdict(list)
    for s in skills:
        by_cat[s.category].append(s.skill_name)
    parts = []
    for cat, skill_list in by_cat.items():
        parts.append(f'<category name="{cat}">')
        parts.append(", ".join(skill_list))
        parts.append("</category>")
    return "\n".join(parts)


def _build_examples_xml(examples: list) -> str:
    """Build <examples> XML."""
    parts = []
    for ex in examples:
        w = (ex.weak_bullet or "").replace("<", "&lt;").replace(">", "&gt;")
        s = (ex.strong_bullet or "").replace("<", "&lt;").replace(">", "&gt;")
        parts.append(f"<example>\n<weak>{w}</weak>\n<strong>{s}</strong>\n</example>")
    return "\n".join(parts) if parts else "<example><weak>N/A</weak><strong>N/A</strong></example>"


def _build_resume_structure_xml(sections: list) -> str:
    """Build <resume_structure> XML."""
    if not sections:
        return "<section name='Summary' type='ai_writable' />\n<section name='Experience' type='ai_writable' />\n<section name='Competencies' type='ai_writable' />"
    parts = []
    for s in sections:
        name = s.get("name", "Section")
        stype = s.get("type", "ai_writable")
        parts.append(f"<section name='{name}' type='{stype}' />")
    return "\n".join(parts)


async def generate(
    db: AsyncSession,
    application: Application,
    jd_text: str,
    dynamic_prompt: str | None = None,
    company_profile: str | None = None,
    temperature_override: float | None = None,
) -> dict:
    """
    Tailoring generation after JD extraction. Cold path: extract LLM (persist requirements)
    then phase-2 LLM; warm path (JD hash matches stored extraction): phase-2 only.
    Persists ApplicationVersion, SelectedBullets, RelevanceRankings; requirements come from DB.
    """
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required. Complete onboarding first.")
    bullets = await get_bullets(db)
    skills = await get_skills(db)
    log.info(
        "Starting generation | app_id=%s | bullet_count=%d | skills_count=%d | jd_word_count=%d",
        application.application_id, len(bullets), len(skills), len((jd_text or "").split()),
    )
    if not bullets:
        raise ValueError("Add bullets to your bank before generating recommendations.")
    examples = await get_examples(db)

    jd_hash = _jd_hash(jd_text)

    existing = await db.execute(
        select(ExtractedJDRequirements).where(
            ExtractedJDRequirements.application_id == application.application_id
        )
    )
    ext_row = existing.scalar_one_or_none()
    if ext_row and getattr(ext_row, "source_jd_hash", None) == jd_hash:
        extraction = ext_row
        log.info("JD extraction reuse | app_id=%s | phase2_only", application.application_id)
    else:
        await extract_and_persist_jd_requirements(
            db, application, jd_text, usage_trigger="extract_jd_for_generation"
        )
        ext_fresh = await db.execute(
            select(ExtractedJDRequirements).where(
                ExtractedJDRequirements.application_id == application.application_id
            )
        )
        extraction = ext_fresh.scalar_one()

    bullet_bank_xml = _build_bullet_bank_xml(bullets)
    skills_xml = _build_skills_bank_xml(skills)
    examples_xml = _build_examples_xml(examples)
    resume_structure_xml = _build_resume_structure_xml([])

    user_profile = f"""Name: {profile.full_name}
Location: {profile.location or ''}
Target titles: {', '.join(profile.target_titles or [])}
Target industries: {', '.join(profile.target_industries or [])}
Seniority: {profile.seniority_level}
Employment type: {profile.employment_type}
Emphasise: {', '.join(profile.emphasis_skills or [])}
Exclude: {', '.join(profile.exclusions or [])}
Tone: {profile.preferred_tone}
Min bullets per role: {getattr(profile, "min_bullets_per_role", 3)} (target minimum for each expanded role when enough relevant bank bullets exist)
Max bullets per role: {profile.max_bullets_per_role}
Page limit: {profile.page_limit}"""

    static_prompt = profile.static_prompt or ""
    app_instructions = ""
    if dynamic_prompt:
        app_instructions = f"\n<application_instructions>\n{dynamic_prompt}\n</application_instructions>\n"

    company_profile_block = ""
    if company_profile and company_profile.strip():
        company_profile_block = f"\n<company_profile>\n{company_profile.strip()}\n</company_profile>\n"
    else:
        company_profile_block = (
            "\n<note>No employer/company profile provided. Proceed based on the job description alone. "
            "Match bullets to JD requirements; do not infer or speculate about the employer. Be concise.</note>\n"
        )

    template_str = _load_phase2_prompt_template()
    pre_extracted = {
        "explicit_requirements": extraction.explicit_requirements or [],
        "implicit_requirements": extraction.implicit_requirements or [],
        "key_skills": extraction.key_skills or [],
        "seniority_signals": extraction.seniority_signals or [],
        "valued_adjacent_capabilities": getattr(extraction, "valued_adjacent_capabilities", None)
        or [],
    }
    pre_extracted_json = json.dumps(pre_extracted, ensure_ascii=False)
    prompt = template_str.replace("{pre_extracted_json}", pre_extracted_json)
    prompt = prompt.replace("{jd_text}", jd_text or "")

    jd_plain = (jd_text or "").strip()
    log.debug(
        "Generation JD injection | app_id=%s | jd_text_length=%d | jd_preview_first_200=%s",
        application.application_id,
        len(jd_plain),
        jd_plain[:200].replace("\n", " "),
    )
    log.debug(
        "Pre-extracted | app_id=%s | explicit_count=%d | implicit_count=%d | key_skills_count=%d | seniority_signals_count=%d",
        application.application_id,
        len(extraction.explicit_requirements or []),
        len(extraction.implicit_requirements or []),
        len(extraction.key_skills or []),
        len(extraction.seniority_signals or []),
    )

    prompt = prompt.replace("{examples_content}", examples_xml)
    prompt = prompt.replace("{user_profile_content}", user_profile)
    prompt = prompt.replace("{static_prompt}", static_prompt)
    prompt = prompt.replace("{skills_bank_content}", skills_xml)
    prompt = prompt.replace("{bullet_bank_content}", bullet_bank_xml)
    prompt = prompt.replace("{resume_structure_content}", resume_structure_xml)
    prompt = prompt.replace("{company_profile_block}", company_profile_block)
    prompt = prompt.replace("{application_instructions_tag}", app_instructions)
    baseline_block = _build_baseline_resume_block(application, profile)
    prompt = prompt.replace("{baseline_resume_block}", baseline_block)
    baseline_text = (getattr(profile, "baseline_extracted_text", None) or "").strip()
    n_baseline = _estimate_baseline_bullet_count(baseline_text) if baseline_text else 0
    baseline_hint = ""
    if n_baseline > 12:
        baseline_hint = (
            f"\nThe baseline resume has approximately {n_baseline} experience bullets. "
            "When the bank allows, select enough bullets to provide comparable depth (up to the page budget).\n"
        )
    prompt = prompt.replace("{baseline_bullet_hint}", baseline_hint)
    prompt = prompt.replace(
        "{preserve_threshold_rule}",
        _preserve_threshold_rule(profile.bullet_preserve_threshold),
    )
    prompt = prompt.replace("{max_total_bullets}", str(profile.page_limit * 12))
    prompt = prompt.replace("{min_bullets_per_role}", str(getattr(profile, "min_bullets_per_role", 3)))
    prompt = prompt.replace("{max_bullets_per_role}", str(profile.max_bullets_per_role))
    # Generation mode: conservative / balanced / aggressive
    generation_mode = getattr(application, "generation_mode", None) or "balanced"
    prompt = prompt.replace("{generation_mode}", generation_mode)

    log.debug(
        "Generation prompt built | app_id=%s | prompt_char_count=%d | prompt_token_approx=%d",
        application.application_id,
        len(prompt),
        len(prompt) // 4,
    )

    cfg = await get_effective_config(db, "generation")
    provider = get_provider(cfg.get("provider"))
    temp = temperature_override if temperature_override is not None else cfg.get("temperature", 0.3)
    result = await provider.complete(
        model=cfg.get("model", "claude-sonnet-4-20250514"),
        system_prompt="You are a resume tailoring engine. Return ONLY valid JSON.",
        user_message=prompt,
        temperature=temp,
        max_tokens=cfg.get("max_tokens", 8192),
    )

    await record_llm_call(
        db,
        application_id=application.application_id,
        trigger="tailoring_generate",
        provider=str(cfg.get("provider") or "anthropic"),
        model=str(cfg.get("model", "claude-sonnet-4-20250514")),
        result=result,
        system_prompt="You are a resume tailoring engine. Return ONLY valid JSON.",
        user_message=prompt,
    )

    parsed = result.get("parsed")
    raw_content = result.get("content") or ""
    log.debug(
        "Generation LLM raw | app_id=%s | content_length=%d | parsed_is_none=%s | parsed_top_keys=%s",
        application.application_id,
        len(raw_content),
        parsed is None,
        list(parsed.keys())[:20] if isinstance(parsed, dict) else [],
    )
    if not parsed:
        raw_preview = raw_content[:500]
        log.error("Generation JSON parse failure | app_id=%s | raw_preview=%s", application.application_id, raw_preview)
        raise ValueError("Generation produced an unexpected result. Please try again.")

    competencies_raw = parsed.get("competencies")
    _comp_sample = str(competencies_raw)[:500] if competencies_raw is not None else "None"
    log.debug(
        "Competencies before normalize | app_id=%s | raw_type=%s | sample=%s",
        application.application_id,
        type(competencies_raw).__name__,
        _comp_sample,
    )

    bullet_id_set = {b.bullet_id for b in bullets}
    sel_raw = parsed.get("selected_bullets")
    sel_count_raw = len(sel_raw) if isinstance(sel_raw, list) else 0
    valid_ids_in_bank = 0
    sample_ids: list[str] = []
    if isinstance(sel_raw, list):
        for sb in sel_raw:
            if not isinstance(sb, dict):
                continue
            bid = sb.get("source_bullet_id")
            sid = str(bid) if bid is not None else ""
            if len(sample_ids) < 8:
                sample_ids.append(sid or "(missing)")
            if sid and sid in bullet_id_set:
                valid_ids_in_bank += 1
    by_role: dict[str, int] = defaultdict(int)
    if isinstance(sel_raw, list):
        for sb in sel_raw:
            if isinstance(sb, dict):
                rc = str(sb.get("role_company") or sb.get("roleCompany") or "")
                by_role[rc or "(unknown)"] += 1
    log.info(
        "Generation parsed | app_id=%s | selected_bullets_raw=%d | valid_source_ids_in_bank=%d | sample_ids=%s | by_role=%s",
        application.application_id,
        sel_count_raw,
        valid_ids_in_bank,
        sample_ids[:8],
        dict(by_role),
    )

    parsed["competencies"] = _normalize_competencies(parsed.get("competencies") or [])
    log.debug(
        "Competencies after normalize | app_id=%s | categories_count=%d",
        application.application_id,
        len(parsed.get("competencies") or []),
    )

    ext = {
        "explicit_requirements": extraction.explicit_requirements or [],
        "implicit_requirements": extraction.implicit_requirements or [],
        "key_skills": extraction.key_skills or [],
        "seniority_signals": extraction.seniority_signals or [],
        "valued_adjacent_capabilities": getattr(extraction, "valued_adjacent_capabilities", None)
        or [],
    }
    parsed["extracted_jd_requirements"] = ext

    # Create new version (avoid lazy load on application.versions)
    max_ver_result = await db.execute(
        select(func.max(ApplicationVersion.version_number)).where(
            ApplicationVersion.application_id == application.application_id
        )
    )
    max_ver = max_ver_result.scalar() or 0
    version_number = int(max_ver) + 1
    version_id = f"ver_{uuid.uuid4().hex[:12]}"
    version = ApplicationVersion(
        version_id=version_id,
        application_id=application.application_id,
        version_number=version_number,
        trigger="generation",
        summary_text=parsed.get("summary", ""),
        competencies=parsed.get("competencies", []),
        role_display_modes=parsed.get("role_display_modes", {}),
        condensed_lines=parsed.get("condensed_lines", {}),
    )
    db.add(version)
    await db.flush()

    bullet_ids = {b.bullet_id: b for b in bullets}
    selected_data = parsed.get("selected_bullets")
    if not isinstance(selected_data, list):
        selected_data = []

    ext_dict = {
        "explicit_requirements": extraction.explicit_requirements or [],
        "implicit_requirements": extraction.implicit_requirements or [],
        "key_skills": extraction.key_skills or [],
        "seniority_signals": extraction.seniority_signals or [],
        "valued_adjacent_capabilities": getattr(
            extraction, "valued_adjacent_capabilities", None
        ) or [],
    }
    # Algorithmic relevance for all bullets (single source of truth — not LLM)
    algo_preview = compute_relevance_scores(jd_text, ext_dict, bullets, set())
    algo_rank_map = {
        str(r.get("bullet_id")): float(r.get("relevance_score") or 0) for r in algo_preview
    }
    parsed["_algo_rank_map"] = algo_rank_map
    for sb in selected_data:
        if not isinstance(sb, dict):
            continue
        resolved = _resolve_canonical_bullet_id(sb.get("source_bullet_id"), bullet_ids)
        if resolved:
            sb["source_bullet_id"] = resolved

    for sb in selected_data:
        if not isinstance(sb, dict):
            continue
        bid = sb.get("source_bullet_id")
        bid_key = str(bid) if bid is not None else ""
        if bid_key and bid_key in algo_rank_map:
            sb["relevance_score"] = int(round(algo_rank_map[bid_key]))
        else:
            # LLM may return fractional scores; DB + API expect integers 0–100
            sb["relevance_score"] = int(round(float(sb.get("relevance_score") or 0)))

    valid_bank_count = sum(
        1 for sb in selected_data if isinstance(sb, dict) and sb.get("source_bullet_id") in bullet_ids
    )
    if valid_bank_count < 2:
        kept = [
            sb
            for sb in selected_data
            if isinstance(sb, dict) and sb.get("source_bullet_id") in bullet_ids
        ]
        fallback_rows = _fallback_selected_rows_from_algo(
            bullets, algo_preview, bullet_ids, profile.page_limit
        )
        max_total = min(max(profile.page_limit * 6, 6), 48)
        seen_ids = {sb["source_bullet_id"] for sb in kept}
        for row in fallback_rows:
            if len(kept) >= max_total:
                break
            rid = row.get("source_bullet_id")
            if rid and rid not in seen_ids:
                kept.append(row)
                seen_ids.add(rid)
        if len(kept) < 2 and fallback_rows:
            selected_data = fallback_rows[:max_total]
        else:
            selected_data = kept
        parsed["selected_bullets"] = selected_data
        log.info(
            "Generation fallback by relevance | app_id=%s | reason=valid_bank_count_lt_2 | "
            "valid_before=%d | rows_after=%d",
            application.application_id,
            valid_bank_count,
            len(selected_data),
        )
        for sb in selected_data:
            if not isinstance(sb, dict):
                continue
            bid = sb.get("source_bullet_id")
            bid_key = str(bid) if bid is not None else ""
            if bid_key and bid_key in algo_rank_map:
                sb["relevance_score"] = int(round(algo_rank_map[bid_key]))
            else:
                sb["relevance_score"] = int(round(float(sb.get("relevance_score") or 0)))

        await _rewrite_fallback_bullets_for_jd(
            selected_data, jd_text, bullet_ids, db, application.application_id
        )

    count_before_early_career = len(selected_data)
    _ensure_early_career_roles_represented(selected_data, bullets, parsed)
    injected_early_career = len(selected_data) - count_before_early_career
    log.info(
        "Generation after early-career | app_id=%s | selected_bullets_count=%d | early_career_injected=%d",
        application.application_id,
        len(selected_data),
        injected_early_career,
    )
    log.debug(
        "Generation after early-career detail | app_id=%s | by_role_post=%s",
        application.application_id,
        {
            str(sb.get("role_company") or ""): sb.get("source_bullet_id")
            for sb in selected_data
            if isinstance(sb, dict)
        },
    )
    parsed["selected_bullets"] = selected_data
    _apply_bullet_preserve_threshold(
        selected_data, bullet_ids, profile.bullet_preserve_threshold
    )
    selected_data = _dedup_selected_bullets(selected_data)
    parsed["selected_bullets"] = selected_data
    parsed.pop("_algo_rank_map", None)
    final_ids = [
        str(sb.get("source_bullet_id"))
        for sb in selected_data
        if isinstance(sb, dict) and sb.get("source_bullet_id")
    ]
    log.debug(
        "Generation before persist | app_id=%s | final_selected_count=%d | final_source_bullet_ids=%s",
        application.application_id,
        len(selected_data),
        final_ids[:30],
    )
    created_selected = []
    for i, sb in enumerate(selected_data):
        src_id = sb.get("source_bullet_id")
        if src_id not in bullet_ids:
            continue
        src = bullet_ids[src_id]
        date_range = f"{src.date_range_start or ''} – {src.date_range_end or ''}".strip(" –")
        sel_bullet = SelectedBullet(
            selected_bullet_id=f"sb_{uuid.uuid4().hex[:8]}",
            version_id=version_id,
            source_bullet_id=src_id,
            role_company=sb.get("role_company", src.company),
            role_title=sb.get("role_title", src.job_title),
            date_range=date_range or None,
            original_text=sb.get("original_text", src.bullet_text),
            rewritten_text=sb.get("rewritten_text", src.bullet_text),
            display_mode=sb.get("display_mode", "expanded"),
            relevance_score=int(round(float(sb.get("relevance_score") or 0))),
            role_city=sb.get("role_city") or getattr(src, "city", None),
            role_country=sb.get("role_country") or getattr(src, "country", None),
            role_product=sb.get("role_product") or getattr(src, "product", None),
            sort_order=i,
            preserved=bool(sb.get("preserved")),
        )
        db.add(sel_bullet)
        created_selected.append((sel_bullet, sb.get("matched_jd_requirements", [])))

    dropped_invalid = len(selected_data) - len(created_selected)
    if dropped_invalid > 0:
        log.warning(
            "Generation dropped bullets (invalid source_bullet_id) | app_id=%s | dropped=%d | persisted=%d",
            application.application_id,
            dropped_invalid,
            len(created_selected),
        )

    selected_ids = {sb.get("source_bullet_id") for sb in selected_data if sb.get("source_bullet_id")}
    rankings = compute_relevance_scores(jd_text, ext_dict, bullets, selected_ids)
    created_rankings = []
    for rk in rankings:
        bid = rk.get("bullet_id")
        if bid in bullet_ids:
            rank = RelevanceRanking(
                ranking_id=f"rk_{uuid.uuid4().hex[:8]}",
                version_id=version_id,
                bullet_id=bid,
                relevance_score=int(round(float(rk.get("relevance_score", 0)))),
                selected_by_ai=bool(rk.get("selected", False)),
            )
            db.add(rank)
            created_rankings.append(rank)

    # ATS score (keyword + semantic + penalties)
    resume_content_parts = [parsed.get("summary", "")]
    for sb in selected_data:
        resume_content_parts.append(sb.get("rewritten_text", ""))
    for comp in parsed.get("competencies", []):
        if isinstance(comp, dict) and not comp.get("omitted"):
            skills = comp.get("skills")
            if isinstance(skills, list):
                resume_content_parts.extend(s for s in skills if isinstance(s, str))
            elif isinstance(skills, str) and skills.strip():
                resume_content_parts.append(skills.strip())
        elif isinstance(comp, str) and comp.strip():
            resume_content_parts.append(comp.strip())
    resume_content = " ".join(resume_content_parts)
    sections = _build_ats_sections_from_parsed(parsed, selected_data)
    ats_result = compute_score_for_version(jd_text, resume_content, sections)
    version.ats_score = float(ats_result.final_score or ats_result.score)
    application.latest_ats_score = float(ats_result.final_score or ats_result.score)

    # Clear stale baseline comparison when a new version is generated
    application.baseline_comparison_snapshot = None
    application.selected_resume_source = None

    await db.flush()
    await db.refresh(version)
    await db.refresh(application)
    log.info(
        "Generation complete | app_id=%s | version_id=%s | selected_bullet_count=%d | ats_score=%d",
        application.application_id,
        version_id,
        len(created_selected),
        ats_result.final_score or ats_result.score,
    )
    return {
        "version_id": version_id,
        "version_number": version_number,
        "extracted_jd_requirements": {
            "explicit_requirements": extraction.explicit_requirements,
            "implicit_requirements": extraction.implicit_requirements,
            "key_skills": extraction.key_skills,
            "seniority_signals": extraction.seniority_signals,
            "valued_adjacent_capabilities": getattr(
                extraction, "valued_adjacent_capabilities", None
            ) or [],
            "extracted_keywords": extraction.extracted_keywords,
        },
        "summary": version.summary_text,
        "selected_bullets": [
            {
                "selected_bullet_id": sb.selected_bullet_id,
                "source_bullet_id": sb.source_bullet_id,
                "role_company": sb.role_company,
                "role_title": sb.role_title,
                "role_city": sb.role_city,
                "role_country": sb.role_country,
                "role_product": sb.role_product,
                "original_text": sb.original_text,
                "rewritten_text": sb.rewritten_text,
                "relevance_score": sb.relevance_score,
                "display_mode": sb.display_mode,
                "matched_jd_requirements": mjd,
                "preserved": sb.preserved,
                "tailoring_changed": bullet_tailoring_changed(sb.original_text, sb.rewritten_text),
            }
            for sb, mjd in created_selected
        ],
        "competencies": version.competencies,
        "role_display_modes": version.role_display_modes,
        "condensed_lines": version.condensed_lines,
        "relevance_rankings": [
            {"bullet_id": r.bullet_id, "relevance_score": r.relevance_score, "selected_by_ai": r.selected_by_ai}
            for r in created_rankings
        ],
        "ats_score": {
            "score": ats_result.final_score or ats_result.score,
            "keyword_score": ats_result.keyword_score,
            "semantic_score": ats_result.semantic_score,
            "final_score": ats_result.final_score or ats_result.score,
            "matched_keywords": ats_result.matched_keywords,
            "missing_keywords": ats_result.missing_keywords,
        },
    }
