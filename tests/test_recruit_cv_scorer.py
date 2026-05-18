"""Tests for cv_scorer — scoring logic (no live LLM)."""
import json
import pytest
from unittest.mock import AsyncMock, patch
from agents.recruitbot.cv_scorer import (
    WEIGHTS,
    CriterionScore,
    ScoringResult,
    _classify,
    _parse_scoring_json,
    compute_total,
    score_cv,
)


class TestClassify:
    def test_phu_hop(self):
        assert _classify(75.0) == "Phù hợp"
        assert _classify(100.0) == "Phù hợp"

    def test_can_xem_xet(self):
        assert _classify(50.0) == "Cần xem xét"
        assert _classify(74.9) == "Cần xem xét"

    def test_khong_phu_hop(self):
        assert _classify(49.9) == "Không phù hợp"
        assert _classify(0.0) == "Không phù hợp"


class TestComputeTotal:
    def test_example_from_spec(self):
        scores = {
            "experience": CriterionScore(score=8, reasoning=""),
            "hard_skills": CriterionScore(score=6, reasoning=""),
            "education": CriterionScore(score=8, reasoning=""),
            "language": CriterionScore(score=7, reasoning=""),
            "culture": CriterionScore(score=10, reasoning=""),
        }
        total = compute_total(scores)
        assert abs(total - 76.0) < 0.1

    def test_all_zeros(self):
        scores = {k: CriterionScore(score=0, reasoning="") for k in WEIGHTS}
        assert compute_total(scores) == 0.0

    def test_all_tens(self):
        scores = {k: CriterionScore(score=10, reasoning="") for k in WEIGHTS}
        assert abs(compute_total(scores) - 100.0) < 0.01

    def test_weights_sum_to_one(self):
        assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9


class TestParseScoringJson:
    def _make_response(self, **kwargs) -> str:
        base = {
            "candidate_name": "Nguyen Van A",
            "candidate_email": "a@example.com",
            "candidate_phone": "0901234567",
            "years_experience": 5,
            "level": "mid",
            "scores": {
                "experience": {"score": 8, "reasoning": "Good"},
                "hard_skills": {"score": 7, "reasoning": "Solid"},
                "education": {"score": 8, "reasoning": "Relevant"},
                "language": {"score": 7, "reasoning": "TOEIC 700"},
                "culture": {"score": 6, "reasoning": "Generic"},
            },
            "summary": "Strong candidate",
            "salary_suggestion": "",
            "salary_reasoning": "",
        }
        base.update(kwargs)
        return json.dumps(base)

    def test_parses_valid_response(self):
        data = _parse_scoring_json(self._make_response())
        assert data["candidate_name"] == "Nguyen Van A"

    def test_strips_markdown_fences(self):
        raw = f"```json\n{self._make_response()}\n```"
        data = _parse_scoring_json(raw)
        assert "candidate_name" in data

    def test_invalid_json_raises(self):
        with pytest.raises(json.JSONDecodeError):
            _parse_scoring_json("not json at all")


class TestScoreCv:
    @pytest.mark.asyncio
    async def test_returns_scoring_result(self):
        mock_json = json.dumps({
            "candidate_name": "Le Thi B",
            "candidate_email": "b@nois.vn",
            "candidate_phone": "0912345678",
            "years_experience": 6,
            "level": "senior",
            "scores": {
                "experience": {"score": 8, "reasoning": "6 nam"},
                "hard_skills": {"score": 6, "reasoning": "3/5 match"},
                "education": {"score": 8, "reasoning": "Dung yeu cau"},
                "language": {"score": 7, "reasoning": "TOEIC 750"},
                "culture": {"score": 10, "reasoning": "Cover letter cu the"},
            },
            "summary": "Ung vien tot, thieu AWS",
            "salary_suggestion": "18-24 trieu/thang gross",
            "salary_reasoning": "Senior 6 nam",
        })
        with patch("agents.recruitbot.cv_scorer.send_chat", new=AsyncMock(return_value=mock_json)):
            result = await score_cv("CV content", "JD content")

        assert isinstance(result, ScoringResult)
        assert result.candidate_name == "Le Thi B"
        assert result.classification == "Phù hợp"
        assert abs(result.total_score - 76.0) < 0.1
        assert result.salary_suggestion == "18-24 trieu/thang gross"

    @pytest.mark.asyncio
    async def test_salary_only_for_phu_hop(self):
        mock_json = json.dumps({
            "candidate_name": "C",
            "candidate_email": "",
            "candidate_phone": "",
            "years_experience": 1,
            "level": "junior",
            "scores": {
                "experience": {"score": 2, "reasoning": ""},
                "hard_skills": {"score": 3, "reasoning": ""},
                "education": {"score": 5, "reasoning": ""},
                "language": {"score": 3, "reasoning": ""},
                "culture": {"score": 3, "reasoning": ""},
            },
            "summary": "Thieu kinh nghiem",
            "salary_suggestion": "15-20 trieu",
            "salary_reasoning": "Junior",
        })
        with patch("agents.recruitbot.cv_scorer.send_chat", new=AsyncMock(return_value=mock_json)):
            result = await score_cv("CV", "JD")

        assert result.classification == "Không phù hợp"
        assert result.salary_suggestion == ""

    @pytest.mark.asyncio
    async def test_empty_cv_raises(self):
        with pytest.raises(ValueError, match="CV text is empty"):
            await score_cv("  ", "JD")

    @pytest.mark.asyncio
    async def test_empty_jd_raises(self):
        with pytest.raises(ValueError, match="JD text is empty"):
            await score_cv("CV", "  ")


class TestRedFlags:
    def _base_response(self, red_flags) -> str:
        return json.dumps({
            "candidate_name": "A",
            "candidate_email": "",
            "candidate_phone": "",
            "years_experience": 3,
            "level": "mid",
            "scores": {
                "experience": {"score": 7, "reasoning": ""},
                "hard_skills": {"score": 7, "reasoning": ""},
                "education": {"score": 7, "reasoning": ""},
                "language": {"score": 7, "reasoning": ""},
                "culture": {"score": 7, "reasoning": ""},
            },
            "summary": "OK",
            "salary_suggestion": "",
            "salary_reasoning": "",
            "red_flags": red_flags,
        })

    @pytest.mark.asyncio
    async def test_red_flags_populated_from_llm_response(self):
        flags = ["Nhảy việc: 3 công ty trong 2 năm (TB 8 tháng)", "Gap 5 tháng 01/2023–05/2023"]
        with patch("agents.recruitbot.cv_scorer.send_chat", new=AsyncMock(return_value=self._base_response(flags))):
            result = await score_cv("CV", "JD")
        assert result.red_flags == flags

    @pytest.mark.asyncio
    async def test_red_flags_empty_list_when_no_issues(self):
        with patch("agents.recruitbot.cv_scorer.send_chat", new=AsyncMock(return_value=self._base_response([]))):
            result = await score_cv("CV", "JD")
        assert result.red_flags == []

    @pytest.mark.asyncio
    async def test_red_flags_defaults_to_empty_when_field_missing(self):
        response = json.dumps({
            "candidate_name": "B",
            "candidate_email": "",
            "candidate_phone": "",
            "years_experience": 2,
            "level": "junior",
            "scores": {
                "experience": {"score": 5, "reasoning": ""},
                "hard_skills": {"score": 5, "reasoning": ""},
                "education": {"score": 5, "reasoning": ""},
                "language": {"score": 5, "reasoning": ""},
                "culture": {"score": 5, "reasoning": ""},
            },
            "summary": "OK",
            "salary_suggestion": "",
            "salary_reasoning": "",
        })
        with patch("agents.recruitbot.cv_scorer.send_chat", new=AsyncMock(return_value=response)):
            result = await score_cv("CV", "JD")
        assert result.red_flags == []
