"""Integration tests for CV screening pipeline (no live LLM, no Teams)."""
import json
import uuid
from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from agents.recruitbot import job_store
from agents.recruitbot.candidate_store import get_candidates_for_date
from agents.recruitbot.cv_scorer import score_cv
from agents.recruitbot.daily_digest import build_digest, get_yesterday_digest


@pytest.fixture(autouse=True)
def reset_jobs():
    job_store.clear_all()
    yield
    job_store.clear_all()


_MOCK_SCORE_JSON = json.dumps({
    "candidate_name": "Tran Thi C",
    "candidate_email": "c@nois.vn",
    "candidate_phone": "0933333333",
    "years_experience": 4,
    "level": "mid",
    "scores": {
        "experience": {"score": 8, "reasoning": "Du kinh nghiem"},
        "hard_skills": {"score": 8, "reasoning": "4/5 ky nang"},
        "education": {"score": 8, "reasoning": "Dung yeu cau"},
        "language": {"score": 7, "reasoning": "TOEIC 720"},
        "culture": {"score": 9, "reasoning": "Cover letter chi tiet"},
    },
    "summary": "Ung vien phu hop, co kinh nghiem solid",
    "salary_suggestion": "15-20 trieu/thang gross",
    "salary_reasoning": "Mid-level 4 nam",
})


class TestPipelineHappyPath:
    @pytest.mark.asyncio
    async def test_score_and_classify_phu_hop(self):
        with patch("agents.recruitbot.cv_scorer.send_chat", new=AsyncMock(return_value=_MOCK_SCORE_JSON)):
            result = await score_cv("CV content here", "JD content here")
        assert result.classification == "Phù hợp"
        assert result.total_score >= 75
        assert result.salary_suggestion != ""
        assert result.candidate_name == "Tran Thi C"

    def test_digest_with_phu_hop_shows_salary(self):
        from agents.recruitbot.candidate_store import CandidateRecord
        rec = CandidateRecord(
            candidate_id=str(uuid.uuid4()),
            job_id="FE-001",
            candidate_name="Tran Thi C",
            candidate_email="c@nois.vn",
            candidate_phone="",
            total_score=80.0,
            classification="Phù hợp",
            summary="Ung vien phu hop",
            salary_suggestion="15-20 trieu/thang gross",
            scoring_detail={},
            source="upload",
            received_at="2026-05-14T08:00:00+00:00",
            cv_filename="cv_tran_thi_c.pdf",
        )
        digest = build_digest([rec])
        assert "Tran Thi C" in digest
        assert "15-20 trieu" in digest
        assert "✅" in digest

    def test_job_store_crud(self):
        job_store.add_job("FE-001", "Frontend Engineer", "React, TypeScript required")
        j = job_store.get_job("FE-001")
        assert j is not None
        assert j["title"] == "Frontend Engineer"
        assert job_store.remove_job("FE-001") is True
        assert job_store.get_job("FE-001") is None
