"""Tests for baseline comparison verdict logic (ATS + JD coverage, no HR)."""

from app.services.baseline_comparison_service import _compute_verdict_ats


class TestBaselineVerdictAts:
    def test_tailored_wins_on_ats(self):
        verdict = _compute_verdict_ats(
            baseline_ats_score=50,
            tailored_ats_score=70,
            new_keywords=["python"],
            lost_keywords=[],
            jd_only_tailored=[],
            jd_only_baseline=[],
        )
        assert verdict["verdict"] == "use_tailored"
        assert "keyword" in verdict["summary"].lower() or "tailored" in verdict["summary"].lower()
        assert any("20 points higher" in r or "ATS" in r for r in verdict["reasons"])

    def test_baseline_wins_on_ats(self):
        verdict = _compute_verdict_ats(
            baseline_ats_score=70,
            tailored_ats_score=50,
            new_keywords=[],
            lost_keywords=[],
            jd_only_tailored=[],
            jd_only_baseline=[],
        )
        assert verdict["verdict"] == "use_baseline"

    def test_close_call_when_similar(self):
        verdict = _compute_verdict_ats(
            baseline_ats_score=60,
            tailored_ats_score=62,
            new_keywords=[],
            lost_keywords=[],
            jd_only_tailored=[],
            jd_only_baseline=[],
        )
        assert verdict["verdict"] == "close_call"

    def test_jd_only_tailored_favors_tailored(self):
        verdict = _compute_verdict_ats(
            baseline_ats_score=50,
            tailored_ats_score=50,
            new_keywords=[],
            lost_keywords=[],
            jd_only_tailored=["Cloud experience", "Team leadership"],
            jd_only_baseline=[],
        )
        assert verdict["verdict"] == "use_tailored"

    def test_lost_keywords_noted(self):
        verdict = _compute_verdict_ats(
            baseline_ats_score=60,
            tailored_ats_score=60,
            new_keywords=[],
            lost_keywords=["docker", "kubernetes"],
            jd_only_tailored=[],
            jd_only_baseline=[],
        )
        assert any("drop" in r.lower() or "kubernetes" in r.lower() for r in verdict["reasons"])
