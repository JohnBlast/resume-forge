"""Tests for bracket-balanced JSON extraction from LLM text."""

from __future__ import annotations

import json

from app.utils.json_extract import parse_json_object_from_text


def test_plain_object() -> None:
    d = parse_json_object_from_text('{"overall_score": 72, "gaps": []}')
    assert d == {"overall_score": 72, "gaps": []}


def test_preamble_and_nested() -> None:
    payload = {
        "overall_score": 80,
        "category_scores": {"a": 1, "nested": {"x": 2}},
        "gaps": [{"jd_requirement": "Python", "resume_status": "not_addressed"}],
    }
    text = "Here is the assessment:\n" + json.dumps(payload) + "\nHope this helps."
    out = parse_json_object_from_text(text)
    assert out == payload


def test_markdown_fence() -> None:
    inner = '{"overall_score": 55, "gaps": []}'
    text = f"```json\n{inner}\n```"
    assert parse_json_object_from_text(text) == {"overall_score": 55, "gaps": []}


def test_greedy_regex_would_break_nested_string_values() -> None:
    """Nested braces inside JSON values must not confuse extraction."""
    obj = {"overall_score": 70, "note": "Use {curly} only in strings", "gaps": []}
    text = json.dumps(obj)
    assert parse_json_object_from_text(text) == obj
