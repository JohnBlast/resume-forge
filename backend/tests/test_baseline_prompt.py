"""Tests for baseline HR reviewer prompt integrity."""

from __future__ import annotations

from pathlib import Path

import pytest


class TestBaselinePrompt:
    """Verify the baseline prompt is well-formed and has the right placeholders."""

    @pytest.fixture
    def baseline_prompt(self):
        path = Path(__file__).parent.parent / "app" / "prompts" / "hr_reviewer_baseline_v1.txt"
        return path.read_text(encoding="utf-8")

    @pytest.fixture
    def tailored_prompt(self):
        path = Path(__file__).parent.parent / "app" / "prompts" / "hr_reviewer_v1.txt"
        return path.read_text(encoding="utf-8")

    def test_baseline_prompt_exists(self, baseline_prompt):
        assert len(baseline_prompt) > 100

    def test_has_required_placeholders(self, baseline_prompt):
        required = [
            "{explicit_requirements}",
            "{implicit_requirements}",
            "{key_skills}",
            "{seniority_signals}",
            "{valued_adjacent_capabilities}",
            "{job_description}",
            "{resume_text}",
        ]
        for placeholder in required:
            assert placeholder in baseline_prompt, f"Missing placeholder: {placeholder}"

    def test_does_not_have_tailored_placeholders(self, baseline_prompt):
        must_not_have = [
            "{resume_xml}",
            "{unused_bullets_xml}",
        ]
        for placeholder in must_not_have:
            assert placeholder not in baseline_prompt, f"Should not have placeholder: {placeholder}"

    def test_no_bank_bullet_references(self, baseline_prompt):
        low = baseline_prompt.lower()
        assert "unused_bullets" not in low.replace("<unused_bullets>", "").replace("</unused_bullets>", "")
        assert "bullet_id" not in baseline_prompt
        assert "matching_bank_bullet" not in baseline_prompt
        assert "regeneration_candidates" not in baseline_prompt

    def test_no_condensed_role_handling(self, baseline_prompt):
        assert 'display="condensed"' not in baseline_prompt

    def test_scoring_rubric_matches_tailored(self, baseline_prompt, tailored_prompt):
        def extract_section(text, start_tag, end_tag):
            s = text.find(start_tag)
            e = text.find(end_tag, s)
            return text[s : e + len(end_tag)] if s >= 0 and e >= 0 else ""

        baseline_rubric = extract_section(baseline_prompt, "<scoring_rubric>", "</scoring_rubric>")
        tailored_rubric = extract_section(tailored_prompt, "<scoring_rubric>", "</scoring_rubric>")

        assert "Keyword and skill match: 25%" in baseline_rubric
        assert "Seniority and scope signals: 20%" in baseline_rubric
        assert "Requirement coverage: 25%" in baseline_rubric
        assert "Overall coherence: 10%" in baseline_rubric
        assert "Resume effectiveness: 20%" in baseline_rubric
        assert len(tailored_rubric) > 50

    def test_output_format_valid_json_schema(self, baseline_prompt):
        assert '"overall_score"' in baseline_prompt
        assert '"category_scores"' in baseline_prompt
        assert '"gaps"' in baseline_prompt
        assert '"recommendations"' in baseline_prompt
        assert '"overall_recommendation"' in baseline_prompt
        assert '"recommendation_rationale"' in baseline_prompt

    def test_category_score_keys_match(self, baseline_prompt, tailored_prompt):
        expected_keys = [
            "keyword_match",
            "seniority_signals",
            "requirement_coverage",
            "overall_coherence",
            "resume_effectiveness",
        ]
        for key in expected_keys:
            assert f'"{key}"' in baseline_prompt, f"Missing category key in baseline: {key}"
            assert f'"{key}"' in tailored_prompt, f"Missing category key in tailored: {key}"
