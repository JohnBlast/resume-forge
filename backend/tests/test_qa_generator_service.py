"""Unit tests for Q&A generator helpers (classification, evidence, strategy)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.schemas.qa_generator import EvidenceBulletSchema
from app.services.qa_generator_service import (
    _flatten_classified,
    confidence_from_inputs,
    decide_strategy,
    extract_json_array_from_text,
    infer_question_type_heuristic,
    map_evidence_for_question,
    parse_questions_input,
    resolve_tone_for_qa,
    split_numbered_block,
)


def test_classify_behavioral_question() -> None:
    assert (
        infer_question_type_heuristic("Tell me about a time you led a team through a challenge")
        == "behavioral"
    )


def test_classify_fit_motivation() -> None:
    assert infer_question_type_heuristic("Why do you want to work here?") == "fit_motivation"


def test_classify_skill_validation() -> None:
    assert (
        infer_question_type_heuristic("Describe your experience with Python") == "skill_validation"
    )


def test_classify_gap_probing() -> None:
    skills = {"Java", "SQL"}
    assert infer_question_type_heuristic("Have you used Kotlin?", skills) == "gap_probing"


def test_classify_logistics() -> None:
    assert infer_question_type_heuristic("When can you start?") == "logistics"


def test_classify_sensitive() -> None:
    assert infer_question_type_heuristic("What's your current salary?") == "sensitive"


def test_multipart_split() -> None:
    txt = "1. First question\n2. Second question"
    assert len(split_numbered_block(txt)) == 2


def _bullet(bid: str, text: str) -> SimpleNamespace:
    return SimpleNamespace(
        bullet_id=bid,
        company="Acme",
        job_title="Eng",
        bullet_text=text,
    )


def test_evidence_mapping_direct() -> None:
    b = _bullet("b1", "Led Python team of 8 engineers building APIs")
    bank = {"b1": b}
    ev, gap, _ = map_evidence_for_question(
        "Python team engineers APIs leadership",
        ["b1"],
        bank,
        [],
    )
    assert len(ev) >= 1
    assert ev[0].relevance in ("direct", "adjacent")
    assert not gap


def test_evidence_mapping_adjacent() -> None:
    b = _bullet("b2", "Shipped Java microservices for payments using Spring")
    bank = {"b2": b}
    ev, _, _ = map_evidence_for_question(
        "Java microservices payments experience",
        [],
        bank,
        [],
    )
    assert len(ev) >= 1
    assert ev[0].relevance in ("adjacent", "transferable", "direct")


def test_evidence_mapping_no_match() -> None:
    b = _bullet("b3", "Marketing campaigns")
    ev, _, _ = map_evidence_for_question(
        "Quantum computing research publications",
        [],
        {"b3": b},
        [],
    )
    assert ev == []


def test_strategy_strong_match() -> None:
    ev = [
        EvidenceBulletSchema(bullet_id="a", bullet_text="x", relevance="direct"),
    ]
    assert decide_strategy("behavioral", ev, False) == "strong_match"


def test_strategy_gap_reframe() -> None:
    assert decide_strategy("behavioral", [], True) == "gap_reframe"


def test_parse_questions_limit() -> None:
    qs = [f"Q{i}" for i in range(15)]
    out = parse_questions_input(qs)
    assert len(out) == 10


def test_extract_json_array() -> None:
    s = '[{"a":1}]'
    assert extract_json_array_from_text(s) == [{"a": 1}]


def test_resolve_tone_defaults_to_preset() -> None:
    from unittest.mock import MagicMock

    async def _run() -> None:
        db = MagicMock()
        p = SimpleNamespace()
        _tp, src, preset, ws = await resolve_tone_for_qa(db, p)
        assert src == "preset"
        assert preset == "balanced"
        assert ws is None

    asyncio.run(_run())


def test_confidence_bounds() -> None:
    ev = [EvidenceBulletSchema(bullet_id="a", bullet_text="x", relevance="direct")]
    c = confidence_from_inputs(ev, "strong_match", 0.8)
    assert 0 <= c <= 1


def test_flatten_structure_guides_not_split() -> None:
    """Bullet sub-points that are structure guides must NOT be split into separate work items."""
    classified = [
        {
            "question_text": "Tell us about a time you contributed to improving a complex B2B product\n"
            "- Who were the users\n"
            "- What problem the product solved\n"
            "- Why it was complex\n"
            "- What was your contribution\n"
            "- What was the outcome",
            "question_type": "behavioral",
            "has_structure_guides": True,
            "structure_guides": [
                "Who were the users",
                "What problem the product solved",
                "Why it was complex",
                "What was your contribution",
                "What was the outcome",
            ],
        }
    ]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 1, f"Expected 1 work item, got {len(flat)}"
    assert flat[0]["question_type"] == "behavioral"
    assert len(flat[0].get("structure_guides", [])) == 5


def test_flatten_independent_questions_split() -> None:
    """Genuinely independent questions must be split into separate work items."""
    classified = [
        {
            "question_text": "Application logistics",
            "question_type": "logistics",
            "has_structure_guides": False,
            "independent_sub_questions": [
                "What is your availability to start?",
                "Are you willing to relocate?",
                "Do you require visa sponsorship?",
            ],
        }
    ]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 3


def test_flatten_simple_question() -> None:
    """A simple question with no sub-parts passes through as-is."""
    classified = [
        {
            "question_text": "Why are you interested in this role?",
            "question_type": "fit_motivation",
        }
    ]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 1
    assert flat[0]["question_text"] == "Why are you interested in this role?"
    assert "structure_guides" not in flat[0]


def test_flatten_mixed_batch() -> None:
    """A batch with different question types is handled correctly."""
    classified = [
        {
            "question_text": "Tell us about a time you led a team\n"
            "- What was the challenge\n"
            "- What was the outcome",
            "question_type": "behavioral",
            "has_structure_guides": True,
            "structure_guides": ["What was the challenge", "What was the outcome"],
        },
        {
            "question_text": "Why do you want to work here?",
            "question_type": "fit_motivation",
        },
        {
            "question_text": "Logistics",
            "question_type": "logistics",
            "has_structure_guides": False,
            "independent_sub_questions": ["When can you start?", "Willing to relocate?"],
        },
    ]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 4
    assert flat[0].get("structure_guides") == ["What was the challenge", "What was the outcome"]
    assert "structure_guides" not in flat[1]
    assert "structure_guides" not in flat[2]
    assert "structure_guides" not in flat[3]


def test_flatten_legacy_sub_questions() -> None:
    """Legacy sub_questions format still works for backward compatibility."""
    classified = [
        {
            "question_text": "Parent",
            "question_type": "behavioral",
            "sub_questions": ["First part", "Second part"],
        }
    ]
    flat = _flatten_classified(classified, set())
    assert len(flat) == 2
    assert flat[0]["question_text"] == "First part"
    assert flat[1]["question_text"] == "Second part"
