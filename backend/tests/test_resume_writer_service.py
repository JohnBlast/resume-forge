"""Unit tests for resume assembly text building."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.services.resume_writer_service import (
    assembly_to_print_html,
    build_export_assembly,
    structured_to_plain_text,
)


def test_structured_to_plain_text_formats_sections() -> None:
    assembly = {
        "header_lines": ["Jane Doe", "SF | jane@example.com"],
        "summary": "PM with 10 years experience.",
        "experience": [
            {
                "company": "Acme",
                "title": "PM",
                "date_range": "2020–Present",
                "bullets": ["Shipped product", "Led team"],
            }
        ],
        "skills": [
            {"category": "Tools", "skills_line": "Jira, Figma"},
        ],
    }
    text = structured_to_plain_text(assembly, skills_mode="fill")
    assert "Jane Doe" in text
    assert "PROFESSIONAL SUMMARY" in text
    assert "PM with 10 years" in text
    assert "PROFESSIONAL EXPERIENCE" in text
    assert "Acme" in text
    assert "• Shipped product" in text
    assert "SKILLS & COMPETENCIES" in text
    assert "Jira" in text


def test_structured_to_plain_text_skills_keep_omits_skills_block() -> None:
    assembly = {
        "header_lines": ["Jane Doe"],
        "summary": "PM.",
        "experience": [],
        "skills": [{"category": "Tools", "skills_line": "Jira"}],
    }
    text = structured_to_plain_text(assembly, skills_mode="keep")
    assert "SKILLS & COMPETENCIES" not in text
    assert "Jira" not in text


def test_assembly_to_print_html_preserves_strong_tags_in_bullets() -> None:
    assembly = {
        "header_lines": ["Jane Doe"],
        "summary": "PM.",
        "experience": [
            {
                "company": "Acme",
                "title": "PM",
                "bullets": [
                    "Built <strong>ML-powered Bond Recommender</strong>; <strong>increased hit rate 10%</strong>.",
                ],
            }
        ],
        "skills": [],
    }
    html = assembly_to_print_html(assembly, skills_mode="skip")
    assert "<strong>ML-powered Bond Recommender</strong>" in html
    assert "<strong>increased hit rate 10%</strong>" in html
    assert "&lt;strong&gt;" not in html


def test_assembly_to_print_html_strips_p_tags_from_summary() -> None:
    """TipTap stores summary as <p>...</p>; block tags must be stripped so they don't show in PDF."""
    assembly = {
        "header_lines": ["Jane Doe"],
        "summary": "<p>Product Manager with 5+ years driving hardware and platform product strategy.</p>",
        "experience": [],
        "skills": [],
    }
    html = assembly_to_print_html(assembly, skills_mode="skip")
    assert "Product Manager with 5+ years driving hardware" in html
    assert "&lt;p&gt;" not in html  # escaped <p> must not appear (would show as literal text)


def test_assembly_to_print_html_strips_div_span_from_summary() -> None:
    """Block tags div/span are stripped like p so they don't show as literal text."""
    assembly = {
        "header_lines": ["Jane Doe"],
        "summary": "<div><span>Engineer with 10+ years experience.</span></div>",
        "experience": [],
        "skills": [],
    }
    html = assembly_to_print_html(assembly, skills_mode="skip")
    assert "Engineer with 10+ years experience" in html
    assert "&lt;div&gt;" not in html
    assert "&lt;span&gt;" not in html


def test_build_export_assembly_groups_roles() -> None:
    profile = SimpleNamespace(
        full_name="Test User",
        location="NYC",
        email="t@example.com",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(
        company_name="TargetCo",
        role_title="Engineer",
        jd_text="Python required",
    )
    v = SimpleNamespace(
        summary_text="Great engineer.",
        competencies=[{"category": "Lang", "skills": ["Python"], "omitted": False}],
        role_display_modes={},
        condensed_lines={},
    )
    b1 = SimpleNamespace(
        source_bullet_id="b1",
        role_company="OldCo",
        role_title="Dev",
        date_range="2018–2020",
        display_mode="expanded",
        rewritten_text="Did A",
        original_text="Did A",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    b2 = SimpleNamespace(
        source_bullet_id="b2",
        role_company="OldCo",
        role_title="Dev",
        date_range="2018–2020",
        display_mode="expanded",
        rewritten_text="Did B",
        original_text="Did B",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    out = build_export_assembly(profile, application, v, [b1, b2])
    assert "TargetCo" in out["document_title"]
    assert len(out["experience"]) == 1
    assert len(out["experience"][0]["bullets"]) == 2
    assert out["skills"][0]["category"] == "Lang"
    assert "Python" in out["skills"][0]["skills_line"]
    assert out.get("early_careers") is None


def test_build_export_assembly_early_careers_split() -> None:
    profile = SimpleNamespace(
        full_name="Test User",
        location="NYC",
        email="t@example.com",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(
        company_name="TargetCo",
        role_title="Engineer",
        jd_text="Python required",
    )
    v = SimpleNamespace(
        summary_text="Great engineer.",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="NewCo",
        role_title="Lead",
        date_range="2022–Present",
        display_mode="expanded",
        rewritten_text="Recent work",
        original_text="Recent work",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="expanded",
        rewritten_text="Early task",
        original_text="Early task",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    bank_map = {
        "m1": {"early_career": False},
        "e1": {"early_career": True},
    }
    out = build_export_assembly(profile, application, v, [main_b, early_b], bank_map)
    assert len(out["experience"]) == 1
    assert out["experience"][0]["company"] == "NewCo"
    ec = out.get("early_careers")
    assert ec is not None
    assert ec["heading"] == "Early Careers (2015–2017)"
    assert len(ec["lines"]) == 1
    assert ec["lines"][0]["title"] == "Intern"
    assert ec["lines"][0]["company"] == "OldCo"
    assert "Early task" in ec["lines"][0]["text"]


def test_build_export_assembly_early_uses_condensed_lines_when_bullet_html_empty() -> None:
    """Early careers export must use version.condensed_lines when rewritten/original are empty."""
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(company_name="T", role_title="E", jd_text="")
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={"OldCo": "condensed"},
        condensed_lines={"OldCo": "Intern, OldCo: Shipped internal tools"},
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="NewCo",
        role_title="Lead",
        date_range="2022–Present",
        display_mode="expanded",
        rewritten_text="Main",
        original_text="Main",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="condensed",
        rewritten_text="",
        original_text="",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    bank_map = {
        "m1": {"early_career": False, "company": "NewCo", "job_title": "Lead"},
        "e1": {"early_career": True, "company": "OldCo", "job_title": "Intern"},
    }
    out = build_export_assembly(profile, application, v, [main_b, early_b], bank_map)
    ec = out.get("early_careers")
    assert ec is not None
    assert len(ec["lines"]) == 1
    assert "Shipped internal tools" in ec["lines"][0]["text"]


def test_build_export_assembly_condensed_lines_case_insensitive() -> None:
    """condensed_lines keys may differ in case from role_company."""
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(company_name="T", role_title="E", jd_text="")
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={"OldCo": "condensed"},
        condensed_lines={"oldco": "Intern, OldCo: Mixed case key line"},
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="NewCo",
        role_title="Lead",
        date_range="2022–Present",
        display_mode="expanded",
        rewritten_text="Main",
        original_text="Main",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="condensed",
        rewritten_text="",
        original_text="",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    bank_map = {
        "m1": {"early_career": False, "company": "NewCo", "job_title": "Lead"},
        "e1": {"early_career": True, "company": "OldCo", "job_title": "Intern"},
    }
    out = build_export_assembly(profile, application, v, [main_b, early_b], bank_map)
    ec = out.get("early_careers")
    assert ec is not None
    assert "Mixed case key line" in ec["lines"][0]["text"]


def test_build_export_assembly_early_from_source_bullet_when_bank_map_empty() -> None:
    """Early career must be detected from ORM source_bullet; bank_map alone can miss rows."""
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(company_name="T", role_title="E", jd_text="")
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        source_bullet=None,
        role_company="NewCo",
        role_title="Lead",
        date_range="2022–Present",
        display_mode="expanded",
        rewritten_text="Main",
        original_text="Main",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        source_bullet=SimpleNamespace(early_career=True),
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="expanded",
        rewritten_text="<p>Early line</p>",
        original_text="<p>Early line</p>",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    out = build_export_assembly(profile, application, v, [main_b, early_b], {})
    assert len(out["experience"]) == 1
    ec = out.get("early_careers")
    assert ec is not None
    assert len(ec["lines"]) == 1
    assert "Early line" in ec["lines"][0]["text"]


def test_build_export_assembly_early_when_include_early_null() -> None:
    """NULL include_early_careers must not hide Early Careers (truthiness bug would treat None as off)."""
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(
        company_name="T",
        role_title="E",
        jd_text="",
        include_early_careers=None,
    )
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        source_bullet=SimpleNamespace(early_career=True),
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="expanded",
        rewritten_text="Early",
        original_text="Early",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="NewCo",
        role_title="Lead",
        date_range="2020–Present",
        display_mode="expanded",
        rewritten_text="Now",
        original_text="Now",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    out = build_export_assembly(profile, application, v, [main_b, early_b], {})
    ec = out.get("early_careers")
    assert ec is not None
    assert len(ec["lines"]) == 1


def test_build_export_assembly_early_line_from_bank_bullet_text() -> None:
    """When selected bullet text is empty, fall back to bank entry bullet_text."""
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(company_name="T", role_title="E", jd_text="")
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        source_bullet=SimpleNamespace(early_career=True, bullet_text="From bank only"),
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="expanded",
        rewritten_text="",
        original_text="",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="NewCo",
        role_title="Lead",
        date_range="2020–Present",
        display_mode="expanded",
        rewritten_text="Now",
        original_text="Now",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    out = build_export_assembly(profile, application, v, [main_b, early_b], {})
    ec = out.get("early_careers")
    assert ec is not None
    assert len(ec["lines"]) == 1
    assert "From bank only" in ec["lines"][0]["text"]


def test_build_export_assembly_omits_early_when_disabled() -> None:
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(
        company_name="T",
        role_title="E",
        jd_text="",
        include_early_careers=False,
    )
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        role_company="Old",
        role_title="I",
        date_range="2015–2016",
        display_mode="expanded",
        rewritten_text="Early",
        original_text="Early",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="New",
        role_title="L",
        date_range="2020–Present",
        display_mode="expanded",
        rewritten_text="Now",
        original_text="Now",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    bank_map = {"e1": {"early_career": True}, "m1": {"early_career": False}}
    out = build_export_assembly(profile, application, v, [early_b, main_b], bank_map)
    assert out.get("early_careers") is None
    assert len(out["experience"]) == 2


def test_build_export_assembly_excludes_resume_position() -> None:
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(
        company_name="T",
        role_title="E",
        jd_text="",
        resume_excluded_positions=[{"company": "HideCo", "job_title": "Intern"}],
    )
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    show = SimpleNamespace(
        source_bullet_id="s1",
        role_company="ShowCo",
        role_title="Lead",
        date_range="2020–Present",
        display_mode="expanded",
        rewritten_text="Visible",
        original_text="Visible",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    hide = SimpleNamespace(
        source_bullet_id="h1",
        role_company="HideCo",
        role_title="Intern",
        date_range="2018–2019",
        display_mode="expanded",
        rewritten_text="Hidden",
        original_text="Hidden",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    out = build_export_assembly(profile, application, v, [show, hide])
    assert len(out["experience"]) == 1
    assert out["experience"][0]["company"] == "ShowCo"
    assert "HideCo" not in structured_to_plain_text(out, skills_mode="keep")


def test_build_export_assembly_early_ignores_role_exclusions_when_early_enabled() -> None:
    profile = SimpleNamespace(
        full_name="U",
        location="",
        email="",
        phone="",
        linkedin_url="",
    )
    application = SimpleNamespace(
        company_name="T",
        role_title="E",
        jd_text="",
        include_early_careers=True,
        resume_excluded_positions=[{"company": "OldCo", "job_title": "Intern"}],
    )
    v = SimpleNamespace(
        summary_text="S",
        competencies=[],
        role_display_modes={},
        condensed_lines={},
    )
    early_b = SimpleNamespace(
        source_bullet_id="e1",
        source_bullet=SimpleNamespace(early_career=True),
        role_company="OldCo",
        role_title="Intern",
        date_range="2015–2017",
        display_mode="expanded",
        rewritten_text="Early",
        original_text="Early",
        sort_order=0,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    main_b = SimpleNamespace(
        source_bullet_id="m1",
        role_company="NewCo",
        role_title="Lead",
        date_range="2020–Present",
        display_mode="expanded",
        rewritten_text="Now",
        original_text="Now",
        sort_order=1,
        role_city=None,
        role_country=None,
        role_product=None,
    )
    bank_map = {"e1": {"early_career": True}, "m1": {"early_career": False}}
    out = build_export_assembly(profile, application, v, [main_b, early_b], bank_map)
    ec = out.get("early_careers")
    assert ec is not None
    assert len(ec["lines"]) == 1
    assert ec["lines"][0]["company"] == "OldCo"


def test_structured_to_plain_text_early_careers() -> None:
    assembly = {
        "header_lines": ["Jane Doe"],
        "summary": "PM.",
        "experience": [
            {
                "company": "Acme",
                "title": "PM",
                "date_range": "2020–Present",
                "bullets": ["Shipped"],
            }
        ],
        "early_careers": {
            "heading": "Early Careers (2015–2016)",
            "lines": [
                {"title": "Analyst", "company": "Beta", "text": "Did analysis"},
            ],
        },
        "skills": [],
    }
    text = structured_to_plain_text(assembly, skills_mode="keep")
    assert "Early Careers (2015–2016)" in text
    assert "Analyst, Beta: Did analysis" in text or "• Analyst, Beta: Did analysis" in text
