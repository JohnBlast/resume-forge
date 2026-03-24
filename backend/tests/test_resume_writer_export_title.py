"""Tests for Google Doc export title template resolution."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.services.resume_writer_service import _legacy_export_title, _resolve_export_title_template


def _app(company: str = "Acme Corp", role: str = "Product Manager") -> MagicMock:
    a = MagicMock()
    a.company_name = company
    a.role_title = role
    return a


def _profile(full_name: str = "John Herrera") -> MagicMock:
    p = MagicMock()
    p.full_name = full_name
    return p


def test_legacy_export_title():
    t = _legacy_export_title(_app("Co", "Role"))
    assert t == "Resume — Co — Role"


def test_no_template_uses_legacy():
    out = _resolve_export_title_template(None, _profile(), _app())
    assert out == "Resume — Acme Corp — Product Manager"


def test_empty_template_uses_legacy():
    out = _resolve_export_title_template("   ", _profile(), _app())
    assert out == "Resume — Acme Corp — Product Manager"


def test_firstname_lastname_and_job_role():
    out = _resolve_export_title_template(
        "<FirstName_LastName>_Resume (<JobRole>)",
        _profile("John Herrera"),
        _app(),
    )
    assert out == "JOHN_HERRERA_Resume (Product Manager)"


def test_company_first_last():
    out = _resolve_export_title_template(
        "<First>_<Last>_<Company>",
        _profile("Jane Q Doe"),
        _app("BigCo", "Eng"),
    )
    assert out == "Jane_Q Doe_BigCo"


def test_job_role_alias():
    out = _resolve_export_title_template("<JOB_ROLE> at <Company>", _profile(), _app("X", "PM"))
    assert out == "PM at X"


def test_unknown_placeholder_preserved():
    out = _resolve_export_title_template("Hi <Unknown>", _profile(), _app())
    assert "Unknown" in out or "<Unknown>" in out


def test_fallback_when_substitution_empty():
    """Template that sanitizes to empty falls back to legacy."""
    out = _resolve_export_title_template("///", _profile(), _app())
    assert out == "Resume — Acme Corp — Product Manager"


def test_truncation_to_200():
    long_t = "<Company>" * 50
    out = _resolve_export_title_template(long_t, _profile(), _app("Co", "R"))
    assert len(out) <= 200


def test_single_word_name_firstname_lastname():
    out = _resolve_export_title_template("<FirstName_LastName>", _profile("Madonna"), _app())
    assert out == "MADONNA"
