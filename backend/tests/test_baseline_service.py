"""Tests for profile baseline resume service."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.profile import UserProfile
from app.services.baseline_service import (
    _extract_text_from_docx,
    _extract_text_from_pdf,
    delete_profile_baseline,
    profile_has_baseline_resume,
    save_profile_baseline,
)
from app.services.profile_service import PROFILE_ID


async def _ensure_profile(db_session):
    r = await db_session.execute(select(UserProfile).where(UserProfile.profile_id == PROFILE_ID))
    if r.scalar_one_or_none() is None:
        db_session.add(UserProfile(profile_id=PROFILE_ID, full_name="Baseline Test User"))
        await db_session.commit()


class TestTextExtraction:
    """Test text extraction from DOCX and PDF files."""

    def test_extract_text_from_docx(self, tmp_path):
        from docx import Document

        doc = Document()
        doc.add_paragraph("Summary: Experienced engineer")
        doc.add_paragraph("")
        doc.add_paragraph("Led team of 5 engineers")
        path = tmp_path / "test.docx"
        doc.save(str(path))

        result = _extract_text_from_docx(path)
        assert "Experienced engineer" in result
        assert "Led team of 5 engineers" in result
        lines = [l for l in result.split("\n") if l.strip()]
        assert len(lines) == 2

    def test_extract_text_from_docx_empty(self, tmp_path):
        from docx import Document

        doc = Document()
        path = tmp_path / "empty.docx"
        doc.save(str(path))

        result = _extract_text_from_docx(path)
        assert result == ""

    def test_extract_text_from_pdf(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        try:
            from reportlab.pdfgen import canvas

            c = canvas.Canvas(str(pdf_path))
            c.drawString(100, 700, "Senior Software Engineer")
            c.drawString(100, 680, "Built scalable systems")
            c.save()
            result = _extract_text_from_pdf(pdf_path)
            assert "Senior Software Engineer" in result
        except ImportError:
            pytest.skip("reportlab not installed — skipping PDF creation test")


class TestProfileBaselineService:
    """Test save/delete profile baseline."""

    @pytest.fixture
    def docx_content(self, tmp_path):
        from docx import Document

        doc = Document()
        doc.add_paragraph("Test resume content for baseline comparison")
        doc.add_paragraph("10 years of experience in software engineering")
        path = tmp_path / "test_resume.docx"
        doc.save(str(path))
        return path.read_bytes()

    @pytest.mark.asyncio
    async def test_save_profile_baseline(self, db_session, docx_content):
        await _ensure_profile(db_session)
        profile = await save_profile_baseline(db_session, "my_resume.docx", docx_content)
        await db_session.commit()

        assert profile.baseline_original_filename == "my_resume.docx"
        assert "Test resume content" in (profile.baseline_extracted_text or "")
        assert profile_has_baseline_resume(profile)

    @pytest.mark.asyncio
    async def test_save_replaces_existing(self, db_session, docx_content):
        await _ensure_profile(db_session)
        await save_profile_baseline(db_session, "v1.docx", docx_content)
        await db_session.commit()

        await save_profile_baseline(db_session, "v2.docx", docx_content)
        await db_session.commit()

        r = await db_session.execute(select(UserProfile).where(UserProfile.profile_id == PROFILE_ID))
        p = r.scalar_one()
        assert p.baseline_original_filename == "v2.docx"

    @pytest.mark.asyncio
    async def test_delete_profile_baseline(self, db_session, docx_content):
        await _ensure_profile(db_session)
        await save_profile_baseline(db_session, "to_delete.docx", docx_content)
        await db_session.commit()

        await delete_profile_baseline(db_session)
        await db_session.commit()

        r = await db_session.execute(select(UserProfile).where(UserProfile.profile_id == PROFILE_ID))
        p = r.scalar_one()
        assert p.baseline_original_filename is None
        assert not profile_has_baseline_resume(p)

    @pytest.mark.asyncio
    async def test_save_unsupported_format(self, db_session):
        await _ensure_profile(db_session)
        with pytest.raises(ValueError, match="Unsupported file type"):
            await save_profile_baseline(db_session, "resume.txt", b"plain text")

    @pytest.mark.asyncio
    async def test_save_empty_extraction(self, db_session, tmp_path):
        from docx import Document

        await _ensure_profile(db_session)
        doc = Document()
        path = tmp_path / "empty.docx"
        doc.save(str(path))

        with pytest.raises(ValueError, match="Could not extract any text"):
            await save_profile_baseline(db_session, "empty.docx", path.read_bytes())
