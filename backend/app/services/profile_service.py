"""Profile service — onboarding, static prompt auto-generation."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import UserProfile
from app.schemas.profile import UserProfileCreate, UserProfileUpdate

PROFILE_ID = "profile_default"


def _generate_static_prompt(data: dict) -> str:
    """Auto-generate static prompt from profile fields per PRD."""
    max_bullets = data.get("max_bullets_per_role", 5)
    target_titles = ", ".join(data.get("target_titles", []))
    target_industries = ", ".join(data.get("target_industries", []))
    emphasis = ", ".join(data.get("emphasis_skills", [])) if data.get("emphasis_skills") else ""
    exclusions = ", ".join(data.get("exclusions", [])) if data.get("exclusions") else ""
    return f"""<profile_rules>
<identity>
- Full name: {data.get('full_name', '')}
- Location: {data.get('location', '')}
</identity>
<targeting>
- Target titles: {target_titles or 'Not specified'}
- Target industries: {target_industries or 'Not specified'}
- Seniority: {data.get('seniority_level', 'IC')}
- Employment type: {data.get('employment_type', 'Full-time')}
</targeting>
<style>
- Tone: {data.get('preferred_tone', 'Formal')}
- Avoid passive voice, filler phrases, and generic claims
- Lead with measurable impact, not activity descriptions
</style>
<constraints>
- Min bullets per role: {data.get('min_bullets_per_role', 3)} (floor for expanded roles when the bank has enough relevant bullets; condensed-only roles may have one line)
- Max bullets per role: {max_bullets} (ceiling when recommending experience bullets for a role)
- Emphasise: {emphasis or 'None specified'}
- Exclude: {exclusions or 'None'}
</constraints>
</profile_rules>"""


async def get_profile(db: AsyncSession) -> UserProfile | None:
    """Get the single user profile."""
    result = await db.execute(select(UserProfile).where(UserProfile.profile_id == PROFILE_ID))
    return result.scalar_one_or_none()


async def create_profile(db: AsyncSession, data: UserProfileCreate) -> UserProfile:
    """Create the user profile (onboarding)."""
    static_prompt = _generate_static_prompt(data.model_dump(exclude={"profile_id"}))
    profile = UserProfile(
        profile_id=PROFILE_ID,
        full_name=data.full_name,
        location=data.location,
        email=data.email,
        phone=data.phone,
        linkedin_url=data.linkedin_url,
        target_titles=data.target_titles,
        target_industries=data.target_industries,
        seniority_level=data.seniority_level,
        employment_type=data.employment_type,
        emphasis_skills=data.emphasis_skills,
        exclusions=data.exclusions,
        preferred_tone=data.preferred_tone,
        max_bullets_per_role=data.max_bullets_per_role,
        min_bullets_per_role=data.min_bullets_per_role,
        page_limit=data.page_limit,
        bullet_preserve_threshold=data.bullet_preserve_threshold,
        static_prompt=static_prompt,
        export_doc_title_template=data.export_doc_title_template,
        qa_tone_source=data.qa_tone_source,
        qa_tone_preset=data.qa_tone_preset,
        qa_writing_sample=data.qa_writing_sample,
        qa_tone_profile=data.qa_tone_profile,
    )
    db.add(profile)
    await db.flush()
    await db.refresh(profile)
    # Seed default few-shot examples
    from app.services.few_shot_service import DEFAULT_EXAMPLES
    from app.models.few_shot_example import FewShotExample
    import uuid
    for ex in DEFAULT_EXAMPLES:
        few_shot = FewShotExample(
            example_id=f"ex_{uuid.uuid4().hex[:8]}",
            profile_id=PROFILE_ID,
            weak_bullet=ex["weak_bullet"],
            strong_bullet=ex["strong_bullet"],
        )
        db.add(few_shot)
    await db.flush()
    return profile


async def regenerate_static_prompt(db: AsyncSession) -> tuple[str, UserProfile | None]:
    """
    Regenerate static prompt from current profile fields. Returns (new_prompt, profile).
    If profile exists, updates it with the new prompt and returns it. Otherwise returns (default_prompt, None).
    """
    profile = await get_profile(db)
    if not profile:
        # Return a minimal default if no profile
        return _generate_static_prompt({}), None
    merged = {
        "full_name": profile.full_name,
        "location": profile.location,
        "target_titles": profile.target_titles or [],
        "target_industries": profile.target_industries or [],
        "seniority_level": profile.seniority_level,
        "employment_type": profile.employment_type,
        "emphasis_skills": profile.emphasis_skills or [],
        "exclusions": profile.exclusions or [],
        "preferred_tone": profile.preferred_tone,
        "max_bullets_per_role": profile.max_bullets_per_role,
        "min_bullets_per_role": getattr(profile, "min_bullets_per_role", 3),
    }
    new_prompt = _generate_static_prompt(merged)
    profile.static_prompt = new_prompt
    await db.flush()
    await db.refresh(profile)
    return new_prompt, profile


async def update_profile(db: AsyncSession, data: UserProfileUpdate) -> UserProfile | None:
    """Update the user profile."""
    profile = await get_profile(db)
    if not profile:
        return None
    update_data = data.model_dump(exclude_unset=True)
    if update_data:
        merged_src = update_data.get("qa_tone_source", getattr(profile, "qa_tone_source", None) or "preset")
        merged_ws = update_data.get("qa_writing_sample", profile.qa_writing_sample)
        if merged_src == "writing_sample" and len((merged_ws or "").strip()) < 50:
            raise ValueError(
                "qa_writing_sample must be at least 50 characters when qa_tone_source is writing_sample"
            )
        if "qa_writing_sample" in update_data and "qa_tone_profile" not in update_data:
            update_data["qa_tone_profile"] = None
        # Re-generate static prompt if relevant fields changed
        refresh_fields = {"full_name", "target_titles", "target_industries", "seniority_level",
                         "employment_type", "emphasis_skills", "exclusions", "preferred_tone",
                         "max_bullets_per_role", "min_bullets_per_role"}
        min_v = update_data.get(
            "min_bullets_per_role", getattr(profile, "min_bullets_per_role", 3)
        )
        max_v = update_data.get("max_bullets_per_role", profile.max_bullets_per_role)
        if min_v > max_v:
            raise ValueError("min_bullets_per_role cannot exceed max_bullets_per_role")
        if any(k in update_data for k in refresh_fields):
            merged = {**{k: getattr(profile, k) for k in refresh_fields}, **update_data}
            update_data["static_prompt"] = _generate_static_prompt(merged)
        for k, v in update_data.items():
            setattr(profile, k, v)
        await db.flush()
        await db.refresh(profile)
    return profile
