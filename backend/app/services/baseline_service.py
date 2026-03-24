"""Baseline resume — global profile upload, text extraction, per-application baseline HR cache."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.profile import UserProfile
from app.services.profile_service import get_profile

log = logging.getLogger("resumeforge.baseline")

BASELINES_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "baselines"


def _extract_text_from_docx(file_path: Path) -> str:
    """Extract all paragraph text from a DOCX file."""
    from docx import Document

    doc = Document(str(file_path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def _extract_text_from_pdf(file_path: Path) -> str:
    """Extract text from a PDF file using pdfminer.six."""
    try:
        from pdfminer.high_level import extract_text

        return extract_text(str(file_path)).strip()
    except ImportError:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()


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


async def save_profile_baseline(
    db: AsyncSession,
    filename: str,
    content: bytes,
) -> UserProfile:
    """Save baseline resume to profile disk + user_profiles columns. Replaces existing."""
    profile = await get_profile(db)
    if not profile:
        raise ValueError("Profile not found. Create your profile first.")

    delete_profile_baseline_files_only(profile)
    await clear_baseline_caches_for_profile(db, profile.profile_id)

    prof_dir = BASELINES_DIR / "profile" / profile.profile_id
    prof_dir.mkdir(parents=True, exist_ok=True)
    file_path = prof_dir / filename
    file_path.write_bytes(content)

    lower = filename.lower()
    if lower.endswith(".docx"):
        extracted = _extract_text_from_docx(file_path)
    elif lower.endswith(".pdf"):
        extracted = _extract_text_from_pdf(file_path)
    else:
        raise ValueError("Unsupported file type. Use .pdf or .docx")

    if not extracted.strip():
        file_path.unlink(missing_ok=True)
        raise ValueError("Could not extract any text from the uploaded file.")

    backend_root = BASELINES_DIR.parent.parent
    rel_path = str(file_path.relative_to(backend_root))

    profile.baseline_original_filename = filename
    profile.baseline_file_path = rel_path
    profile.baseline_extracted_text = extracted
    log.info(
        "Profile baseline saved | profile_id=%s | filename=%s | text_len=%d",
        profile.profile_id,
        filename,
        len(extracted),
    )
    return profile


def delete_profile_baseline_files_only(profile: UserProfile) -> None:
    """Remove prior baseline file from disk if profile had one."""
    if not profile.baseline_file_path:
        return
    backend_root = BASELINES_DIR.parent.parent
    full_path = backend_root / profile.baseline_file_path
    if full_path.exists():
        full_path.unlink()
    prof_dir = BASELINES_DIR / "profile" / profile.profile_id
    if prof_dir.exists() and not any(prof_dir.iterdir()):
        prof_dir.rmdir()


async def delete_profile_baseline(db: AsyncSession) -> None:
    """Remove profile baseline file and clear stored text + per-app caches."""
    profile = await get_profile(db)
    if not profile:
        return
    delete_profile_baseline_files_only(profile)
    await clear_baseline_caches_for_profile(db, profile.profile_id)
    profile.baseline_original_filename = None
    profile.baseline_file_path = None
    profile.baseline_extracted_text = None
    log.info("Profile baseline deleted | profile_id=%s", profile.profile_id)


def profile_has_baseline_resume(profile: UserProfile | None) -> bool:
    return bool(
        profile
        and profile.baseline_extracted_text
        and profile.baseline_extracted_text.strip()
    )
