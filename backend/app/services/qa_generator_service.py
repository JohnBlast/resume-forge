"""Q&A Generator pipeline — classification, evidence, strategy, generation, polish, tone."""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.application_version import ApplicationVersion
from app.models.bullet_bank import BulletBankEntry
from app.models.extracted_requirements import ExtractedJDRequirements
from app.models.qa_generator import QAQuestionResult, QASession
from app.models.skills_bank import SkillsBankEntry
from app.providers.factory import get_provider
from app.schemas.qa_generator import (
    EvidenceBulletSchema,
    QAGetResponse,
    QAQuestionResultResponse,
    QAGenerateResponse,
    ToneProfileSchema,
)
from app.services.application_service import get_application
from app.services.llm_usage_service import record_llm_call
from app.config import get_settings
from app.services.model_config_service import get_effective_config
from app.services.profile_service import PROFILE_ID, get_profile
from app.services.tone_service import adapt_answer_tone, extract_tone_from_writing_sample, preset_tone_profile, strip_ai_phrases
from app.services.version_service import get_version

log = logging.getLogger("resumeforge.qa")


async def resolve_tone_for_qa(
    db: AsyncSession,
    profile: Any,
    application_id: str | None = None,
) -> tuple[ToneProfileSchema, str, str | None, str | None]:
    """
    Resolve Q&A tone from user profile.
    Returns (tone_profile, tone_source, tone_preset, writing_sample) for QASession snapshot.
    """
    ts = getattr(profile, "qa_tone_source", None) or "preset"
    preset = getattr(profile, "qa_tone_preset", None) or "balanced"
    ws = (getattr(profile, "qa_writing_sample", None) or "").strip()
    if ts == "writing_sample" and len(ws) >= 50:
        cached = getattr(profile, "qa_tone_profile", None)
        if cached and isinstance(cached, dict):
            try:
                return ToneProfileSchema.model_validate(cached), "writing_sample", None, ws
            except Exception:
                pass
        tp = await extract_tone_from_writing_sample(db, ws, application_id=application_id)
        return tp, "writing_sample", None, ws
    return preset_tone_profile(preset), "preset", preset, None


def _load_prompt(name: str) -> str:
    return (Path(__file__).parent.parent / "prompts" / name).read_text(encoding="utf-8")


def extract_json_array_from_text(text: str) -> list | None:
    text = (text or "").strip()
    match = re.search(r"```(?:json)?\s*(\[[\s\S]*?\])\s*```", text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    try:
        arr = json.loads(text)
        if isinstance(arr, list):
            return arr
    except json.JSONDecodeError:
        pass
    match = re.search(r"\[[\s\S]*\]", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


def parse_questions_input(raw: Iterable[str]) -> list[str]:
    """Normalize question list: strip, drop empty, cap at 10."""
    out: list[str] = []
    for line in raw:
        s = (line or "").strip()
        if s:
            out.append(s)
    return out[:10]


def split_numbered_block(text: str) -> list[str]:
    """Split '1. Foo 2. Bar' or one-per-line into questions."""
    t = text.strip()
    if not t:
        return []
    if re.search(r"^\s*\d+[\.)]\s", t, re.MULTILINE) or re.search(r"\d+[\.)]\s", t):
        parts = re.split(r"(?=\d+[\.)]\s)", t)
        return [re.sub(r"^\d+[\.)]\s*", "", p).strip() for p in parts if p.strip()]
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    return lines


def _split_structure_guides_vs_independent(question: str) -> tuple[bool, list[str] | None, list[str] | None]:
    """Heuristic: structure guides vs independent sub-questions.
    Returns (has_structure_guides, structure_guides, independent_sub_questions).
    When in doubt, don't split (matches LLM prompt: 'When in doubt, DO NOT SPLIT').
    """
    q = question.strip()
    if not q:
        return False, None, None
    ql = q.lower()
    # Structure guide indicators: bullets preceded by "Tell us", "Describe", "Please provide"
    if any(x in ql for x in ["tell us about", "describe ", "please provide details", "we're particularly interested"]):
        # Extract bullet-like lines (lines starting with -, •, or numbered)
        lines = [ln.strip() for ln in q.splitlines() if ln.strip()]
        guides = []
        for ln in lines[1:]:  # Skip first line (main question)
            stripped = re.sub(r"^[\-\•\*]\s*", "", ln)
            stripped = re.sub(r"^\d+[\.\)]\s*", "", stripped)
            if stripped and len(stripped) > 3:
                guides.append(stripped)
        if guides:
            return True, guides, None
    # Independent: numbered items on unrelated topics (e.g. "1. Availability? 2. Relocation? 3. Visa?")
    if re.search(r"^\s*\d+[\.\)]\s+", q, re.MULTILINE):
        parts = re.split(r"(?=\d+[\.\)]\s)", q)
        subs = [re.sub(r"^\d+[\.\)]\s*", "", p).strip() for p in parts if p.strip()]
        if len(subs) >= 2:
            # Check if they look independent (short, different topics)
            topics = {"availability", "relocate", "visa", "start date", "salary", "compensation"}
            diverse = sum(1 for s in subs if any(t in s.lower() for t in topics))
            if diverse >= 2 or len(subs) >= 3:
                return False, None, subs
    return False, None, None


def infer_question_type_heuristic(question: str, skill_names: set[str] | None = None) -> str:
    """Keyword-based classification for tests and LLM fallback."""
    ql = question.lower().strip()
    skill_names = skill_names or set()
    if any(
        x in ql
        for x in [
            "salary",
            "compensation",
            "pay expectation",
            "current salary",
            "benefits package",
        ]
    ):
        return "sensitive"
    if any(
        x in ql
        for x in [
            "religion",
            "race",
            "gender",
            "age",
            "disability",
            "marital status",
            "pregnant",
        ]
    ):
        return "sensitive"
    if "when can you start" in ql or (ql.startswith("availability") and "?" not in ql):
        return "logistics"
    if "visa" in ql or "work authorization" in ql or "authorized to work" in ql:
        return "logistics"
    if "relocation" in ql and "?" in ql:
        return "logistics"
    m = re.search(r"have you used ([^?]+)\??", ql)
    if m:
        token = m.group(1).strip().rstrip(".").strip()
        if token and token.lower() not in {s.lower() for s in skill_names}:
            return "gap_probing"
    if "tell me about a time" in ql or "give me an example" in ql or "describe a situation" in ql:
        return "behavioral"
    if "why do you want" in ql or "why this role" in ql or "interest in" in ql or "tell me about yourself" in ql:
        return "fit_motivation"
    if "describe your experience" in ql or "your experience with" in ql:
        return "skill_validation"
    if "have you" in ql and "?" in ql:
        return "gap_probing"
    return "fit_motivation"


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9#+]+", s.lower()))


def _overlap(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(1, len(ta | tb))


def _bullet_date_key(b: BulletBankEntry) -> tuple:
    return (b.end_year or 0, b.end_month or 0, b.start_year or 0)


def _strip_strong_tags(text: str) -> str:
    """Remove <strong>...</strong> HTML tags from tailored bullet text."""
    return re.sub(r"</?strong>", "", text)


def _build_tailored_lookup(
    selected_bullets: list | None,
) -> dict[str, str]:
    """Build source_bullet_id → plain tailored text for bullets that were rewritten.

    Returns only entries where rewritten_text differs from original_text,
    with <strong> tags stripped so Q&A gets clean plain text.
    """
    lookup: dict[str, str] = {}
    for sb in selected_bullets or []:
        orig = (sb.original_text or "").strip()
        rewritten = (sb.rewritten_text or "").strip()
        if rewritten and orig != rewritten:
            lookup[sb.source_bullet_id] = _strip_strong_tags(rewritten)
    return lookup


def map_evidence_for_question(
    question: str,
    selected_ids: list[str],
    bank_by_id: dict[str, BulletBankEntry],
    hr_gap_texts: list[str],
    question_type: str = "",
    jd_requirements: list[str] | None = None,
    max_bullets: int = 5,
    tailored_by_id: dict[str, str] | None = None,
) -> tuple[list[EvidenceBulletSchema], bool, list[str]]:
    """
    Returns evidence bullets (ordered), is_gap flag, warnings.

    For fit_motivation/behavioral questions, enforces company diversity so answers
    draw from multiple roles. Also matches against JD requirements when the question
    itself is too short for meaningful keyword overlap (e.g. "Why DHL?").

    When tailored_by_id is provided, uses the tailored (JD-optimized) text for both
    scoring and output, falling back to original bullet_text when no tailored version exists.
    """
    tailored = tailored_by_id or {}
    warnings: list[str] = []
    gap_hit = any(_overlap(question, g) > 0.08 for g in hr_gap_texts if g)

    # Build a composite match text: the question + JD requirements for broader matching
    match_texts = [question]
    if jd_requirements:
        match_texts.extend(jd_requirements)
    composite = " ".join(match_texts)

    def _best_text(bid: str) -> str:
        """Return tailored text if available, otherwise original bank text."""
        return tailored.get(bid, bank_by_id[bid].bullet_text)

    scored: list[tuple[float, str, str]] = []
    for bid in selected_ids:
        b = bank_by_id.get(bid)
        if not b:
            continue
        txt = _best_text(bid)
        # Score against both the question and the composite (JD-enriched) text
        ov_q = _overlap(question, txt)
        ov_c = _overlap(composite, txt)
        ov = max(ov_q, ov_c * 0.85)  # JD match slightly discounted vs direct question match
        scored.append((ov + 0.15, bid, "direct" if ov_q > 0.12 else "adjacent"))

    for bid, b in bank_by_id.items():
        if bid in selected_ids:
            continue
        txt = _best_text(bid)
        ov_q = _overlap(question, txt)
        ov_c = _overlap(composite, txt)
        ov = max(ov_q, ov_c * 0.85)
        if ov < 0.05:
            continue
        rel = "direct" if ov_q > 0.14 else "adjacent" if ov > 0.08 else "transferable"
        scored.append((ov, bid, rel))

    scored.sort(key=lambda x: -x[0])

    # For fit_motivation and behavioral questions, enforce company diversity:
    # no more than 2 bullets from the same company, and try to cover 2+ companies
    needs_diversity = question_type in ("fit_motivation", "behavioral")

    seen: set[str] = set()
    company_counts: dict[str, int] = {}
    out: list[EvidenceBulletSchema] = []
    deferred: list[tuple[float, str, str]] = []  # bullets skipped for diversity

    for score, bid, rel in scored[:20]:
        if bid in seen:
            continue
        seen.add(bid)
        b = bank_by_id[bid]
        company = b.company

        if needs_diversity and company_counts.get(company, 0) >= 2:
            deferred.append((score, bid, rel))
            continue

        company_counts[company] = company_counts.get(company, 0) + 1
        out.append(
            EvidenceBulletSchema(
                bullet_id=bid,
                bullet_text=_best_text(bid),
                relevance=rel if rel in ("direct", "adjacent", "transferable") else "adjacent",
            )
        )
        if len(out) >= max_bullets:
            break

    # If we didn't fill up, add deferred bullets
    if len(out) < max_bullets:
        for _, bid, rel in deferred:
            out.append(
                EvidenceBulletSchema(
                    bullet_id=bid,
                    bullet_text=_best_text(bid),
                    relevance=rel if rel in ("direct", "adjacent", "transferable") else "adjacent",
                )
            )
            if len(out) >= max_bullets:
                break

    if len(out) >= 2:
        # crude conflict: same company, different digits
        companies: dict[str, list[str]] = {}
        for eb in out:
            b = bank_by_id.get(eb.bullet_id)
            if not b:
                continue
            companies.setdefault(b.company, []).append(eb.bullet_id)
        for comp, bids in companies.items():
            if len(bids) < 2:
                continue
            nums = set()
            for bid in bids:
                tx = bank_by_id[bid].bullet_text
                nums.update(re.findall(r"\b\d+%\b|\b\d+\b", tx))
            if len(nums) > 6:
                warnings.append("Conflicting data found — using most recent entry")

    if not out and gap_hit:
        warnings.append("No direct experience found in your bullet bank")

    return out, gap_hit, warnings


def decide_strategy(
    question_type: str,
    evidence: list[EvidenceBulletSchema],
    gap_hit: bool,
) -> str:
    if question_type in ("logistics", "sensitive"):
        return "decline"
    has_direct = any(e.relevance == "direct" for e in evidence)
    has_any = len(evidence) > 0
    if has_direct and not gap_hit:
        return "strong_match"
    if has_any and not gap_hit:
        return "partial_match"
    if has_any and gap_hit:
        return "gap_reframe"
    if not has_any and gap_hit:
        return "gap_reframe"
    return "gap_reframe"


def confidence_from_inputs(
    evidence: list[EvidenceBulletSchema],
    strategy: str,
    overlap_hint: float,
) -> float:
    ev_score = 0.0
    if any(e.relevance == "direct" for e in evidence):
        ev_score = 0.9
    elif any(e.relevance == "adjacent" for e in evidence):
        ev_score = 0.55
    elif any(e.relevance == "transferable" for e in evidence):
        ev_score = 0.35
    else:
        ev_score = 0.1

    strat_map = {
        "strong_match": 1.0,
        "partial_match": 0.65,
        "gap_reframe": 0.35,
        "decline": 0.5,
    }
    s_score = strat_map.get(strategy, 0.4)
    align = min(1.0, max(0.0, 0.5 + overlap_hint))
    return round(min(1.0, 0.4 * ev_score + 0.3 * s_score + 0.3 * align), 3)


def _classify_batch_heuristic(
    questions: list[str],
    skill_names: set[str],
) -> list[dict[str, Any]]:
    """Heuristic classification: same output format as _classify_batch_llm."""
    out: list[dict[str, Any]] = []
    for q in questions:
        q = (q or "").strip()
        if not q:
            continue
        qt = infer_question_type_heuristic(q, skill_names)
        has_guides, guides, subs = _split_structure_guides_vs_independent(q)
        row: dict[str, Any] = {"question_text": q, "question_type": qt}
        if has_guides and guides:
            row["has_structure_guides"] = True
            row["structure_guides"] = guides
        elif subs and len(subs) >= 2:
            row["independent_sub_questions"] = subs
        out.append(row)
    return out


async def _classify_batch_llm(
    db: AsyncSession,
    questions: list[str],
    application_id: str | None = None,
) -> list[dict[str, Any]]:
    cfg = await get_effective_config(db, "qa_classifier")
    provider = get_provider(cfg.get("provider", "anthropic"))
    xml = "\n".join(f"<q>{q.replace('<', '&lt;').replace('>', '&gt;')}</q>" for q in questions)
    prompt = _load_prompt("qa_classify_v1.txt").replace("{user_questions_xml}", xml)
    system = "You output JSON only."
    res = await provider.complete(
        model=cfg.get("model", "claude-haiku-4-5-20251001"),
        system_prompt=system,
        user_message=prompt,
        temperature=float(cfg.get("temperature", 0.0)),
        max_tokens=min(2048, int(cfg.get("max_tokens", 2048))),
    )
    if application_id:
        await record_llm_call(
            db,
            application_id=application_id,
            trigger="qa_classify",
            provider=str(cfg.get("provider") or "anthropic"),
            model=str(cfg.get("model", "claude-haiku-4-5-20251001")),
            result=res,
            system_prompt=system,
            user_message=prompt,
        )
    content = res.get("content") or ""
    arr = extract_json_array_from_text(content)
    if isinstance(arr, list) and arr:
        return [x for x in arr if isinstance(x, dict)]
    # fallback per question
    return []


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

        # Case 3: Legacy format with sub_questions (backward compat)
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


async def _generate_answers_llm(
    db: AsyncSession,
    context: dict[str, Any],
    application_id: str | None = None,
) -> list[dict[str, Any]]:
    cfg = await get_effective_config(db, "qa")
    provider = get_provider(cfg["provider"])
    gen = _load_prompt("qa_generator_v1.txt")
    user_msg = gen.replace("{target_role_context}", context.get("target_role_context", "(Not provided)"))
    user_msg = user_msg.replace("{user_profile_content}", context["user_profile_content"])
    user_msg = user_msg.replace("{bullet_bank_content}", context["bullet_bank_content"])
    user_msg = user_msg.replace("{skills_bank_content}", context["skills_bank_content"])
    user_msg = user_msg.replace("{extracted_jd_requirements}", context["extracted_jd_requirements"])
    user_msg = user_msg.replace("{hr_gaps}", context["hr_gaps"])
    user_msg = user_msg.replace("{questions_with_classification_and_evidence}", context["questions_block"])
    user_msg = user_msg.replace("{word_limit_instruction}", context.get("word_limit_instruction", ""))
    tone_block = context.get("tone_profile_block") or "(No tone profile — use default professional voice.)"
    user_msg = user_msg.replace("{tone_profile_block}", tone_block)
    system = "You output JSON only: a single JSON array."
    res = await provider.complete(
        model=cfg["model"],
        system_prompt=system,
        user_message=user_msg,
        temperature=float(cfg["temperature"]),
        max_tokens=int(cfg["max_tokens"]),
    )
    if application_id:
        await record_llm_call(
            db,
            application_id=application_id,
            trigger="qa_generate_answers",
            provider=str(cfg["provider"]),
            model=str(cfg["model"]),
            result=res,
            system_prompt=system,
            user_message=user_msg,
        )
    content = res.get("content") or ""
    arr = extract_json_array_from_text(content)
    if not isinstance(arr, list):
        return []
    return [x for x in arr if isinstance(x, dict)]


def _polish_regex(text: str) -> str:
    """Regex-based polish: strip markdown artifacts and AI crutch phrases. No LLM call."""
    if not text or not text.strip():
        return text
    t = text
    # Strip markdown bold/italic
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"\*(.+?)\*", r"\1", t)
    # Remove markdown bullet prefixes at line start (-, •, *)
    t = re.sub(r"(?m)^[\-\•\*]\s+", "", t)
    # Remove numbered list prefixes
    t = re.sub(r"(?m)^\d+[\.\)]\s+", "", t)
    # Strip remnant XML tags
    t = re.sub(r"</?[a-zA-Z][^>]*>", "", t)
    # Strip JSON code fences if any
    t = re.sub(r"```(?:json)?\s*[\s\S]*?```", "", t)
    # Collapse excessive whitespace, fix line breaks
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    t = " ".join(lines) if lines else t
    return strip_ai_phrases(t)


async def _polish_llm(
    db: AsyncSession, text: str, application_id: str | None = None
) -> str:
    if not text.strip():
        return text
    cfg = await get_effective_config(db, "qa")
    provider = get_provider(cfg["provider"])
    p = _load_prompt("qa_polish_v1.txt").replace("{answer_text}", text.replace("<", "&lt;").replace(">", "&gt;"))
    res = await provider.complete(
        model=cfg["model"],
        system_prompt="Editor. Plain text only.",
        user_message=p,
        temperature=0.1,
        max_tokens=min(2048, cfg["max_tokens"]),
    )
    if application_id:
        await record_llm_call(
            db,
            application_id=application_id,
            trigger="qa_polish",
            provider=str(cfg["provider"]),
            model=str(cfg["model"]),
            result=res,
            system_prompt="Editor. Plain text only.",
            user_message=p,
        )
    out = (res.get("content") or "").strip()
    return out or text


@dataclass
class _WorkItem:
    question_text: str
    question_type: str
    evidence: list[EvidenceBulletSchema]
    gap_hit: bool
    warnings: list[str] = field(default_factory=list)
    strategy: str = "strong_match"
    overlap_hint: float = 0.0
    structure_guides: list[str] = field(default_factory=list)


async def run_qa_generate(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    questions_in: list[str],
    max_words: int | None = None,
) -> QAGenerateResponse:
    app = await get_application(db, application_id)
    if not app:
        raise ValueError("Application not found")
    version = await get_version(db, application_id, version_id)
    if not version:
        raise ValueError("Version not found")
    if not version.hr_report:
        raise ValueError("HR review must be completed before Q&A generation")

    questions = parse_questions_input(questions_in)
    if not questions:
        raise ValueError("At least one question required")

    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required")

    # Bullet bank
    bb_result = await db.execute(
        select(BulletBankEntry).where(BulletBankEntry.profile_id == PROFILE_ID)
    )
    bank_list = list(bb_result.scalars().all())
    bank_by_id = {b.bullet_id: b for b in bank_list}
    selected_bullets = version.selected_bullets or []
    selected_ids = [sb.source_bullet_id for sb in selected_bullets]
    tailored_by_id = _build_tailored_lookup(selected_bullets)

    skills_result = await db.execute(
        select(SkillsBankEntry).where(SkillsBankEntry.profile_id == PROFILE_ID)
    )
    skills = list(skills_result.scalars().all())
    skill_names = {s.skill_name for s in skills}

    extracted = (
        await db.execute(
            select(ExtractedJDRequirements).where(
                ExtractedJDRequirements.application_id == application_id
            )
        )
    ).scalar_one_or_none()

    hr = version.hr_report
    hr_gap_texts: list[str] = []
    if hr and hr.gaps:
        for g in hr.gaps:
            if isinstance(g, dict):
                hr_gap_texts.append(str(g.get("detail") or g.get("jd_requirement") or ""))

    # Classification (heuristic by default for cost savings; LLM behind qa_use_llm_classifier)
    settings = get_settings()
    if settings.qa_use_llm_classifier:
        classified = await _classify_batch_llm(db, questions, application_id)
    else:
        classified = _classify_batch_heuristic(questions, skill_names)
    if not classified:
        classified = [
            {"question_text": q, "question_type": infer_question_type_heuristic(q, skill_names)}
            for q in questions
        ]
    flat = _flatten_classified(classified, skill_names)
    if not flat:
        flat = [
            {"question_text": q, "question_type": infer_question_type_heuristic(q, skill_names)}
            for q in questions
        ]

    # Build JD requirements list for evidence matching enrichment
    jd_req_texts: list[str] = []
    if extracted:
        jd_req_texts.extend(extracted.explicit_requirements or [])
        jd_req_texts.extend(extracted.implicit_requirements or [])
        jd_req_texts.extend(extracted.key_skills or [])

    work: list[_WorkItem] = []
    for row in flat:
        qtext = row["question_text"]
        qtype = str(row.get("question_type") or infer_question_type_heuristic(qtext, skill_names))
        # Broader questions (fit_motivation, behavioral) get more evidence and diversity
        broader = qtype in ("fit_motivation", "behavioral")
        max_ev = 8 if broader else 5
        ev, gap_hit, warns = map_evidence_for_question(
            qtext, selected_ids, bank_by_id, hr_gap_texts,
            question_type=qtype,
            jd_requirements=jd_req_texts if broader else None,
            max_bullets=max_ev,
            tailored_by_id=tailored_by_id,
        )
        seen_ids = {e.bullet_id for e in ev}
        structure_guides = row.get("structure_guides") or []
        if structure_guides:
            ev_list = list(ev)
            for guide in structure_guides:
                guide_ev, _, _ = map_evidence_for_question(
                    guide, selected_ids, bank_by_id, hr_gap_texts,
                    question_type=qtype,
                    jd_requirements=jd_req_texts,
                    max_bullets=max_ev,
                    tailored_by_id=tailored_by_id,
                )
                for e in guide_ev:
                    if e.bullet_id not in seen_ids:
                        ev_list.append(e)
                        seen_ids.add(e.bullet_id)
            ev = ev_list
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
                structure_guides=structure_guides,
            )
        )

    # Resolve tone early (needed for tone_profile_block when merging into generation)
    tone_profile, tone_source, tone_preset, writing_sample = await resolve_tone_for_qa(
        db, profile, application_id
    )

    # Context blocks
    # Target role context — company, role, and JD so the LLM knows WHO this is for
    target_role_lines = [
        f"Company: {app.company_name}",
        f"Role: {app.role_title}",
    ]
    if getattr(app, "company_profile", None):
        target_role_lines.append(f"Company profile: {app.company_profile[:500]}")
    if getattr(app, "jd_text", None):
        # Include JD text (truncated to avoid overwhelming the prompt)
        jd_preview = app.jd_text[:2000]
        target_role_lines.append(f"Job description:\n{jd_preview}")

    up_lines = [
        f"Name: {profile.full_name}",
        f"Target titles: {', '.join(profile.target_titles or [])}",
        f"Seniority: {profile.seniority_level}",
        f"Emphasis skills: {', '.join(profile.emphasis_skills or [])}",
    ]
    bullet_xml = []
    for b in sorted(bank_list, key=_bullet_date_key, reverse=True):
        bt = tailored_by_id.get(b.bullet_id, b.bullet_text)
        bullet_xml.append(
            f'<bullet id="{b.bullet_id}" company="{b.company}" title="{b.job_title}">\n{bt}\n</bullet>'
        )
    skills_lines = "\n".join(f"- {s.skill_name} ({s.category})" for s in skills)

    if extracted:
        jd_req = "\n".join(
            [
                "Explicit:",
                "\n".join(f"- {x}" for x in (extracted.explicit_requirements or [])),
                "Implicit:",
                "\n".join(f"- {x}" for x in (extracted.implicit_requirements or [])),
                "Key skills:",
                "\n".join(f"- {x}" for x in (extracted.key_skills or [])),
            ]
        )
    else:
        jd_req = "(Structured JD requirements not available.)"

    hr_block = "\n".join(f"- {g}" for g in hr_gap_texts if g) or "(No gaps listed.)"

    q_block_parts = []
    for i, w in enumerate(work):
        ev_lines = "\n".join(
            f'  - id={e.bullet_id} relevance={e.relevance} text="{e.bullet_text[:220]}"'
            for e in w.evidence
        )
        guides_block = ""
        if getattr(w, "structure_guides", None):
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
    questions_block = "\n".join(q_block_parts)

    word_limit_instruction = ""
    if max_words is not None:
        word_limit_instruction = f"STRICT: Keep each answer to at most {max_words} words."

    # Build tone profile block when merging tone into generation (saves separate LLM pass)
    tone_profile_block = ""
    if settings.qa_merge_tone_in_generation and tone_profile:
        import json as _json
        tone_json = _json.dumps(tone_profile.model_dump(), ensure_ascii=False)
        sample_excerpt = (writing_sample or "")[:800].strip() if writing_sample else "(No writing sample)"
        tone_profile_block = f"Tone profile JSON:\n{tone_json}\n\nWriting sample excerpt:\n{sample_excerpt}"

    context = {
        "target_role_context": "\n".join(target_role_lines),
        "user_profile_content": "\n".join(up_lines),
        "bullet_bank_content": "\n".join(bullet_xml),
        "skills_bank_content": skills_lines or "(empty)",
        "extracted_jd_requirements": jd_req,
        "hr_gaps": hr_block,
        "questions_block": questions_block,
        "word_limit_instruction": word_limit_instruction,
        "tone_profile_block": tone_profile_block,
    }

    gen_raw = await _generate_answers_llm(db, context, application_id)

    # Map answers back by order
    gen_by_index: dict[int, dict[str, Any]] = {}
    for i, row in enumerate(gen_raw):
        gen_by_index[i] = row

    metadata: dict[str, Any] = {
        "model": (await get_effective_config(db, "qa"))["model"],
        "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    }

    await db.execute(delete(QASession).where(QASession.version_id == version_id))

    session_id = f"qa_{uuid.uuid4().hex[:12]}"
    session = QASession(
        session_id=session_id,
        application_id=application_id,
        version_id=version_id,
        tone_source=tone_source,
        tone_preset=tone_preset,
        writing_sample=writing_sample,
        tone_profile=tone_profile.model_dump(),
    )
    db.add(session)
    await db.flush()

    responses: list[QAQuestionResultResponse] = []

    for idx, w in enumerate(work):
        row = gen_by_index.get(idx, {})
        answer_text = str(row.get("answer_text") or "").strip()
        if not answer_text:
            if w.strategy == "decline" and w.question_type == "sensitive":
                answer_text = (
                    "I'd prefer to discuss compensation after we've explored mutual fit. "
                    "I'm open to a conversation about a package that reflects the role's responsibilities and my experience."
                    if "salary" in w.question_text.lower() or "compensation" in w.question_text.lower()
                    else "I'd prefer to keep the focus on how I can contribute in this role."
                )
            elif w.strategy == "decline" and w.question_type == "logistics":
                answer_text = (
                    "I'd be happy to discuss timing and logistics at the appropriate stage of the process."
                )
            else:
                answer_text = (
                    "I don't have direct experience with that specific area. "
                    "I'm motivated to build on my related experience and contribute quickly."
                )

        gap_ack = bool(row.get("gap_acknowledged"))
        if w.strategy == "gap_reframe":
            gap_ack = True

        conf = confidence_from_inputs(w.evidence, w.strategy, w.overlap_hint)
        if w.strategy == "gap_reframe" and not w.evidence:
            conf = min(conf, 0.15)
        if conf < 0.3 and w.warnings:
            pass

        # Pipeline: Polish first (regex by default) → Tone adapt (skip if merged into generation)
        if settings.qa_use_llm_polish:
            polished = strip_ai_phrases(await _polish_llm(db, answer_text, application_id))
        else:
            polished = _polish_regex(answer_text)
        if settings.qa_merge_tone_in_generation and tone_profile_block:
            adapted = polished  # Tone was included in generation; no separate pass
        else:
            adapted = await adapt_answer_tone(
                db,
                polished,
                tone_profile,
                writing_sample=writing_sample,
                application_id=application_id,
            )

        result_id = f"qar_{uuid.uuid4().hex[:12]}"
        qr = QAQuestionResult(
            result_id=result_id,
            session_id=session_id,
            question_text=w.question_text,
            question_type=w.question_type,
            answer_text=adapted,
            answer_strategy=w.strategy,
            confidence=conf,
            evidence_bullets=[e.model_dump() for e in w.evidence],
            gap_acknowledged=gap_ack,
            warnings=w.warnings,
        )
        db.add(qr)
        responses.append(
            QAQuestionResultResponse(
                result_id=result_id,
                question_text=w.question_text,
                question_type=w.question_type,
                answer_text=adapted,
                answer_strategy=w.strategy,
                confidence=conf,
                evidence_bullets=w.evidence,
                gap_acknowledged=gap_ack,
                warnings=w.warnings,
            )
        )

    await db.flush()
    return QAGenerateResponse(
        session_id=session_id,
        tone_profile=tone_profile,
        questions=responses,
        generation_metadata=metadata,
    )


async def get_qa_session_for_version(
    db: AsyncSession,
    application_id: str,
    version_id: str,
) -> QAGetResponse | None:
    result = await db.execute(
        select(QASession)
        .options(selectinload(QASession.question_results))
        .where(
            QASession.application_id == application_id,
            QASession.version_id == version_id,
        )
        .order_by(QASession.created_at.desc())
        .limit(1)
    )
    session = result.scalar_one_or_none()
    if not session:
        return None
    tone = session.tone_profile
    tp = ToneProfileSchema.model_validate(tone) if tone else None
    qs: list[QAQuestionResultResponse] = []
    for r in session.question_results or []:
        ev = [EvidenceBulletSchema.model_validate(x) for x in (r.evidence_bullets or [])]
        qs.append(
            QAQuestionResultResponse(
                result_id=r.result_id,
                question_text=r.question_text,
                question_type=r.question_type,
                answer_text=r.answer_text,
                answer_strategy=r.answer_strategy,
                confidence=r.confidence,
                evidence_bullets=ev,
                gap_acknowledged=r.gap_acknowledged,
                warnings=list(r.warnings or []),
                was_edited=bool(r.was_edited),
                was_copied=bool(r.was_copied),
            )
        )
    return QAGetResponse(
        session_id=session.session_id,
        tone_profile=tp,
        tone_source=session.tone_source,
        tone_preset=session.tone_preset,
        questions=qs,
    )


async def regenerate_one(
    db: AsyncSession,
    application_id: str,
    version_id: str,
    result_id: str,
) -> QAQuestionResultResponse:
    q_sess = (
        await db.execute(
            select(QASession)
            .options(selectinload(QASession.question_results))
            .where(
                QASession.application_id == application_id,
                QASession.version_id == version_id,
            )
            .order_by(QASession.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if not q_sess:
        raise ValueError("No Q&A session for this version")

    target = next((r for r in (q_sess.question_results or []) if r.result_id == result_id), None)
    if not target:
        raise ValueError("Result not found")

    version = await get_version(db, application_id, version_id)
    if not version or not version.hr_report:
        raise ValueError("Version or HR report missing")

    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile required")

    tone_profile, _, _, regen_writing_sample = await resolve_tone_for_qa(
        db, profile, application_id
    )

    bb_result = await db.execute(
        select(BulletBankEntry).where(BulletBankEntry.profile_id == PROFILE_ID)
    )
    bank_list = list(bb_result.scalars().all())
    bank_by_id = {b.bullet_id: b for b in bank_list}
    selected_bullets = version.selected_bullets or []
    selected_ids = [sb.source_bullet_id for sb in selected_bullets]
    tailored_by_id = _build_tailored_lookup(selected_bullets)

    skills_result = await db.execute(
        select(SkillsBankEntry).where(SkillsBankEntry.profile_id == PROFILE_ID)
    )
    skills = list(skills_result.scalars().all())
    skill_names = {s.skill_name for s in skills}

    hr_gap_texts: list[str] = []
    if version.hr_report and version.hr_report.gaps:
        for g in version.hr_report.gaps:
            if isinstance(g, dict):
                hr_gap_texts.append(str(g.get("detail") or g.get("jd_requirement") or ""))

    extracted = (
        await db.execute(
            select(ExtractedJDRequirements).where(
                ExtractedJDRequirements.application_id == application_id
            )
        )
    ).scalar_one_or_none()

    settings = get_settings()
    if settings.qa_use_llm_classifier:
        classified = await _classify_batch_llm(db, [target.question_text], application_id)
    else:
        classified = _classify_batch_heuristic([target.question_text], skill_names)
    if classified and isinstance(classified[0], dict):
        qtype = str(classified[0].get("question_type") or infer_question_type_heuristic(target.question_text, skill_names))
    else:
        qtype = infer_question_type_heuristic(target.question_text, skill_names)

    # Build JD requirements for evidence enrichment
    jd_req_texts: list[str] = []
    if extracted:
        jd_req_texts.extend(extracted.explicit_requirements or [])
        jd_req_texts.extend(extracted.implicit_requirements or [])
        jd_req_texts.extend(extracted.key_skills or [])

    broader = qtype in ("fit_motivation", "behavioral")
    max_ev = 8 if broader else 5
    ev, gap_hit, warns = map_evidence_for_question(
        target.question_text, selected_ids, bank_by_id, hr_gap_texts,
        question_type=qtype,
        jd_requirements=jd_req_texts if broader else None,
        max_bullets=max_ev,
        tailored_by_id=tailored_by_id,
    )
    ov = max((_overlap(target.question_text, bank_by_id[e.bullet_id].bullet_text) for e in ev), default=0.0)
    strat = decide_strategy(qtype, ev, gap_hit)
    w = _WorkItem(
        question_text=target.question_text,
        question_type=qtype,
        evidence=ev,
        gap_hit=gap_hit,
        warnings=warns,
        strategy=strat,
        overlap_hint=ov,
    )

    # Target role context
    app = await get_application(db, application_id)
    target_role_lines = []
    if app:
        target_role_lines = [
            f"Company: {app.company_name}",
            f"Role: {app.role_title}",
        ]
        if getattr(app, "company_profile", None):
            target_role_lines.append(f"Company profile: {app.company_profile[:500]}")
        if getattr(app, "jd_text", None):
            target_role_lines.append(f"Job description:\n{app.jd_text[:2000]}")

    up_lines = [
        f"Name: {profile.full_name}",
        f"Target titles: {', '.join(profile.target_titles or [])}",
        f"Seniority: {profile.seniority_level}",
        f"Emphasis skills: {', '.join(profile.emphasis_skills or [])}",
    ]
    bullet_xml = []
    for b in sorted(bank_list, key=_bullet_date_key, reverse=True):
        bt = tailored_by_id.get(b.bullet_id, b.bullet_text)
        bullet_xml.append(
            f'<bullet id="{b.bullet_id}" company="{b.company}" title="{b.job_title}">\n{bt}\n</bullet>'
        )
    skills_lines = "\n".join(f"- {s.skill_name} ({s.category})" for s in skills)

    if extracted:
        jd_req = "\n".join(
            [
                "Explicit:",
                "\n".join(f"- {x}" for x in (extracted.explicit_requirements or [])),
                "Implicit:",
                "\n".join(f"- {x}" for x in (extracted.implicit_requirements or [])),
                "Key skills:",
                "\n".join(f"- {x}" for x in (extracted.key_skills or [])),
            ]
        )
    else:
        jd_req = "(Structured JD requirements not available.)"

    hr_block = "\n".join(f"- {g}" for g in hr_gap_texts if g) or "(No gaps listed.)"

    ev_lines = "\n".join(
        f'  - id={e.bullet_id} relevance={e.relevance} text="{e.bullet_text[:220]}"'
        for e in w.evidence
    )
    questions_block = (
        f"Question 1:\n"
        f"  text: {w.question_text}\n"
        f"  type: {w.question_type}\n"
        f"  strategy: {w.strategy}\n"
        f"  gap_flag: {w.gap_hit}\n"
        f"  evidence:\n{ev_lines or '  (none)'}\n"
    )

    regen_tone_block = ""
    if settings.qa_merge_tone_in_generation and tone_profile:
        import json as _json
        tone_json = _json.dumps(tone_profile.model_dump(), ensure_ascii=False)
        sample_excerpt = (regen_writing_sample or "")[:800].strip() if regen_writing_sample else "(No writing sample)"
        regen_tone_block = f"Tone profile JSON:\n{tone_json}\n\nWriting sample excerpt:\n{sample_excerpt}"

    context = {
        "target_role_context": "\n".join(target_role_lines),
        "user_profile_content": "\n".join(up_lines),
        "bullet_bank_content": "\n".join(bullet_xml),
        "skills_bank_content": skills_lines or "(empty)",
        "extracted_jd_requirements": jd_req,
        "hr_gaps": hr_block,
        "questions_block": questions_block,
        "tone_profile_block": regen_tone_block,
    }

    gen_raw = await _generate_answers_llm(db, context, application_id)
    row = gen_raw[0] if gen_raw and isinstance(gen_raw[0], dict) else {}
    answer_text = str(row.get("answer_text") or "").strip()
    if not answer_text:
        if w.strategy == "decline" and w.question_type == "sensitive":
            answer_text = (
                "I'd prefer to discuss compensation after we've explored mutual fit. "
                "I'm open to a conversation about a package that reflects the role's responsibilities and my experience."
                if "salary" in w.question_text.lower() or "compensation" in w.question_text.lower()
                else "I'd prefer to keep the focus on how I can contribute in this role."
            )
        elif w.strategy == "decline" and w.question_type == "logistics":
            answer_text = (
                "I'd be happy to discuss timing and logistics at the appropriate stage of the process."
            )
        else:
            answer_text = (
                "I don't have direct experience with that specific area. "
                "I'm motivated to build on my related experience and contribute quickly."
            )

    gap_ack = bool(row.get("gap_acknowledged"))
    if w.strategy == "gap_reframe":
        gap_ack = True

    conf = confidence_from_inputs(w.evidence, w.strategy, w.overlap_hint)
    if w.strategy == "gap_reframe" and not w.evidence:
        conf = min(conf, 0.15)

    # Pipeline: Polish first (regex by default) → Tone adapt (skip if merged)
    if settings.qa_use_llm_polish:
        polished = strip_ai_phrases(await _polish_llm(db, answer_text, application_id))
    else:
        polished = _polish_regex(answer_text)
    if settings.qa_merge_tone_in_generation and regen_tone_block:
        adapted = polished
    else:
        adapted = await adapt_answer_tone(
            db,
            polished,
            tone_profile,
            writing_sample=regen_writing_sample,
            application_id=application_id,
        )

    target.answer_text = adapted
    target.confidence = conf
    target.evidence_bullets = [e.model_dump() for e in w.evidence]
    target.gap_acknowledged = gap_ack
    target.warnings = w.warnings
    target.question_type = w.question_type
    target.answer_strategy = w.strategy
    await db.flush()

    return QAQuestionResultResponse(
        result_id=target.result_id,
        question_text=target.question_text,
        question_type=target.question_type,
        answer_text=adapted,
        answer_strategy=w.strategy,
        confidence=conf,
        evidence_bullets=w.evidence,
        gap_acknowledged=gap_ack,
        warnings=w.warnings,
        was_edited=bool(target.was_edited),
        was_copied=bool(target.was_copied),
    )
