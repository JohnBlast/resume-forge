"""Tests for early-career guarantees during generation."""

from __future__ import annotations

from types import SimpleNamespace

from app.services.generation_service import (
    _build_bullet_bank_xml,
    _ensure_early_career_roles_represented,
    _fallback_selected_rows_from_algo,
    _normalize_competencies,
    _resolve_canonical_bullet_id,
)


def test_build_bullet_bank_xml_early_true_if_any_bullet_flagged() -> None:
    a = SimpleNamespace(
        bullet_id="1",
        company="Co",
        job_title="Dev",
        bullet_text="A",
        date_range_start="2015",
        date_range_end="2016",
        start_month=None,
        start_year=2015,
        end_month=None,
        end_year=2016,
        early_career=False,
        city="",
        country="",
        product="",
    )
    b = SimpleNamespace(
        bullet_id="2",
        company="Co",
        job_title="Dev",
        bullet_text="B",
        date_range_start="2015",
        date_range_end="2016",
        start_month=None,
        start_year=2015,
        end_month=None,
        end_year=2016,
        early_career=True,
        city="",
        country="",
        product="",
    )
    xml = _build_bullet_bank_xml([a, b])
    assert 'early_career="true"' in xml


def test_ensure_early_career_injects_when_model_omits_role() -> None:
    early_b = SimpleNamespace(
        bullet_id="e1",
        company="OldCo",
        job_title="Intern",
        bullet_text="<p>Shipped widgets</p>",
        date_range_start="2015",
        date_range_end="2016",
        start_month=None,
        start_year=2015,
        end_month=None,
        end_year=2016,
        early_career=True,
        city=None,
        country=None,
        product=None,
    )
    main_b = SimpleNamespace(
        bullet_id="m1",
        company="NewCo",
        job_title="PM",
        bullet_text="Led roadmap",
        date_range_start="2020",
        date_range_end="Present",
        start_month=None,
        start_year=2020,
        end_month=None,
        end_year=None,
        early_career=False,
        city=None,
        country=None,
        product=None,
    )
    bank = [early_b, main_b]
    parsed = {
        "selected_bullets": [
            {
                "source_bullet_id": "m1",
                "role_company": "NewCo",
                "role_title": "PM",
                "original_text": main_b.bullet_text,
                "rewritten_text": main_b.bullet_text,
                "display_mode": "expanded",
                "relevance_score": 90,
                "matched_jd_requirements": [],
            }
        ],
        "relevance_rankings": [
            {"bullet_id": "m1", "relevance_score": 90},
            {"bullet_id": "e1", "relevance_score": 5},
        ],
        "role_display_modes": {"NewCo": "expanded"},
        "condensed_lines": {},
    }
    selected = parsed["selected_bullets"]
    _ensure_early_career_roles_represented(selected, bank, parsed)
    assert len(selected) == 2
    assert any(sb.get("source_bullet_id") == "e1" for sb in selected)
    injected = next(sb for sb in selected if sb.get("source_bullet_id") == "e1")
    assert injected.get("display_mode") == "condensed"
    assert parsed["role_display_modes"].get("OldCo") == "condensed"
    assert "OldCo" in parsed["condensed_lines"]


def test_ensure_early_career_noop_when_already_selected() -> None:
    b = SimpleNamespace(
        bullet_id="e1",
        company="OldCo",
        job_title="Intern",
        bullet_text="Task",
        date_range_start="2015",
        date_range_end="2016",
        start_month=None,
        start_year=2015,
        end_month=None,
        end_year=2016,
        early_career=True,
        city=None,
        country=None,
        product=None,
    )
    parsed = {
        "selected_bullets": [
            {
                "source_bullet_id": "e1",
                "role_company": "OldCo",
                "role_title": "Intern",
                "original_text": "Task",
                "rewritten_text": "Task",
                "display_mode": "condensed",
                "relevance_score": 10,
                "matched_jd_requirements": ["x"],
            }
        ],
        "relevance_rankings": [{"bullet_id": "e1", "relevance_score": 10}],
        "role_display_modes": {},
        "condensed_lines": {},
    }
    selected = parsed["selected_bullets"]
    _ensure_early_career_roles_represented(selected, [b], parsed)
    assert len(selected) == 1


def test_normalize_competencies_handles_dict_format() -> None:
    """Valid [{category, skills, omitted}] passes through (normalized)."""
    raw = [
        {"category": "Languages", "skills": ["Python", "SQL"], "omitted": False},
        {"category": "Tools", "skills": ["Jira"], "omitted": True},
    ]
    out = _normalize_competencies(raw)
    assert len(out) == 2
    assert out[0]["category"] == "Languages"
    assert out[0]["skills"] == ["Python", "SQL"]
    assert out[0]["omitted"] is False
    assert out[1]["omitted"] is True


def test_normalize_competencies_handles_flat_strings() -> None:
    """Flat list of skill strings (LLM malformed) becomes one category."""
    raw = ["Python", "SQL", "AWS"]
    out = _normalize_competencies(raw)
    assert len(out) == 1
    assert out[0]["category"] == "Skills"
    assert out[0]["skills"] == ["Python", "SQL", "AWS"]
    assert out[0]["omitted"] is False


def test_normalize_competencies_handles_str_object_no_get_crash() -> None:
    """Mix of dict and str - avoids AttributeError on str.get()."""
    raw = [
        {"category": "Lang", "skills": ["Python"], "omitted": False},
        "SQL",  # malformed: LLM sometimes returns strings
    ]
    out = _normalize_competencies(raw)
    assert len(out) == 2
    assert out[0]["skills"] == ["Python"]
    assert out[1]["category"] == "Skills"
    assert out[1]["skills"] == ["SQL"]


def test_normalize_competencies_empty_and_invalid() -> None:
    assert _normalize_competencies(None) == []
    assert _normalize_competencies("not a list") == []
    assert _normalize_competencies([]) == []


def test_resolve_canonical_bullet_id_exact_and_suffix() -> None:
    bank = {"b_abc123": object(), "b_xyz": object()}
    assert _resolve_canonical_bullet_id("b_abc123", bank) == "b_abc123"
    assert _resolve_canonical_bullet_id("  b_abc123  ", bank) == "b_abc123"
    assert _resolve_canonical_bullet_id("abc123", bank) == "b_abc123"
    assert _resolve_canonical_bullet_id(None, bank) is None
    assert _resolve_canonical_bullet_id("nope", bank) is None


def test_fallback_selected_rows_from_algo_skips_early_career() -> None:
    main = SimpleNamespace(
        bullet_id="m1",
        company="Co",
        job_title="PM",
        bullet_text="Led roadmap",
        date_range_start="2020",
        date_range_end="Present",
        start_month=None,
        start_year=2020,
        end_month=None,
        end_year=None,
        early_career=False,
        city=None,
        country=None,
        product=None,
    )
    early = SimpleNamespace(
        bullet_id="e1",
        company="Old",
        job_title="Intern",
        bullet_text="Task",
        date_range_start="2015",
        date_range_end="2016",
        start_month=None,
        start_year=2015,
        end_month=None,
        end_year=2016,
        early_career=True,
        city=None,
        country=None,
        product=None,
    )
    bank = [early, main]
    bullet_ids = {b.bullet_id: b for b in bank}
    algo_preview = [
        {"bullet_id": "e1", "relevance_score": 99.0},
        {"bullet_id": "m1", "relevance_score": 50.0},
    ]
    rows = _fallback_selected_rows_from_algo(bank, algo_preview, bullet_ids, page_limit=2)
    assert len(rows) == 1
    assert rows[0]["source_bullet_id"] == "m1"
