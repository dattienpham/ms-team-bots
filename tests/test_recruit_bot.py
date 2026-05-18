"""Tests for RecruitBot — bot-level behavior (T1, T3, T4, T5)."""
import json
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.recruitbot import job_store
from agents.recruitbot.bot import RecruitBot
from agents.recruitbot.candidate_store import CandidateRecord, save_candidate
from agents.recruitbot.cv_scorer import CriterionScore, ScoringResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_turn_context(conv_id: str = "conv-1"):
    tc = MagicMock()
    tc.send_activity = AsyncMock()
    tc.activity.conversation.id = conv_id
    return tc


def _collect_replies(tc) -> str:
    """Extract text content from all send_activity calls."""
    parts = []
    for call in tc.send_activity.call_args_list:
        arg = call.args[0]
        if hasattr(arg, "text") and arg.text:
            parts.append(arg.text)
        elif isinstance(arg, str):
            parts.append(arg)
    return " ".join(parts)


def _make_scoring_result(
    email: str = "a@example.com",
    total_score: float = 76.0,
    classification: str = "Phù hợp",
) -> ScoringResult:
    scores = {
        "experience": CriterionScore(score=8, reasoning="Good"),
        "hard_skills": CriterionScore(score=6, reasoning="OK"),
        "education": CriterionScore(score=8, reasoning="Match"),
        "language": CriterionScore(score=7, reasoning="TOEIC"),
        "culture": CriterionScore(score=10, reasoning="Cover letter"),
    }
    return ScoringResult(
        candidate_name="Test User",
        candidate_email=email,
        candidate_phone="",
        years_experience=4.0,
        level="mid",
        scores=scores,
        total_score=total_score,
        classification=classification,
        summary="Good candidate",
        salary_suggestion="15-20 trieu" if classification == "Phù hợp" else "",
        salary_reasoning="Mid level" if classification == "Phù hợp" else "",
    )


def _make_prev_record(email: str = "a@example.com", job_id: str = "FE-001") -> CandidateRecord:
    return CandidateRecord(
        candidate_id=str(uuid.uuid4()),
        job_id=job_id,
        candidate_name="Test User",
        candidate_email=email,
        candidate_phone="",
        total_score=65.0,
        classification="Cần xem xét",
        summary="Previous application",
        salary_suggestion="",
        scoring_detail={},
        source="upload",
        received_at=datetime.now(timezone.utc).isoformat(),
        cv_filename="cv_old.pdf",
    )


@pytest.fixture(autouse=True)
def reset_jobs():
    job_store.clear_all()
    job_store.add_job("BE-001", "Backend Dev", "JD content here")
    yield
    job_store.clear_all()


# ---------------------------------------------------------------------------
# T1 — find_duplicate integration
# ---------------------------------------------------------------------------

class TestCvScreeningDuplicateDetection:
    @pytest.mark.asyncio
    async def test_find_duplicate_called_with_candidate_email(self, tmp_path, monkeypatch):
        """find_duplicate should be called with the scored candidate's email."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        mock_result = _make_scoring_result(email="a@example.com")
        bot = RecruitBot()
        tc = _make_turn_context()

        with patch("agents.recruitbot.bot.score_cv", AsyncMock(return_value=mock_result)):
            with patch("agents.recruitbot.bot.find_duplicate", return_value=None) as mock_dup:
                await bot._handle_cv_screening(tc, "CV text", "cv.pdf", "BE-001", "conv-1")

        mock_dup.assert_called_once_with("a@example.com")

    @pytest.mark.asyncio
    async def test_reply_includes_reapplicant_warning_when_duplicate_found(
        self, tmp_path, monkeypatch
    ):
        """When a previous application exists, the reply must warn HR."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        prev = _make_prev_record(email="a@example.com", job_id="FE-001")
        mock_result = _make_scoring_result(email="a@example.com")
        bot = RecruitBot()
        tc = _make_turn_context()

        with patch("agents.recruitbot.bot.score_cv", AsyncMock(return_value=mock_result)):
            with patch("agents.recruitbot.bot.find_duplicate", return_value=prev):
                await bot._handle_cv_screening(tc, "CV text", "cv.pdf", "BE-001", "conv-1")

        full_reply = _collect_replies(tc)
        assert "Re-applicant" in full_reply

    @pytest.mark.asyncio
    async def test_no_reapplicant_warning_for_new_email(self, tmp_path, monkeypatch):
        """No warning when candidate has never applied before."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        mock_result = _make_scoring_result(email="new@example.com")
        bot = RecruitBot()
        tc = _make_turn_context()

        with patch("agents.recruitbot.bot.score_cv", AsyncMock(return_value=mock_result)):
            with patch("agents.recruitbot.bot.find_duplicate", return_value=None):
                await bot._handle_cv_screening(tc, "CV text", "cv.pdf", "BE-001", "conv-1")

        full_reply = _collect_replies(tc)
        assert "Re-applicant" not in full_reply


# ---------------------------------------------------------------------------
# T3 — /override command
# ---------------------------------------------------------------------------

class TestOverrideCommand:
    @pytest.mark.asyncio
    async def test_override_success_reply(self, tmp_path, monkeypatch):
        """Successful override should confirm the new classification in reply."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        bot = RecruitBot()
        tc = _make_turn_context()
        tc.activity.text = "/override cand-1 Phù hợp Sau khi xem portfolio"
        # Patch the store functions used by bot
        with patch("agents.recruitbot.bot.update_candidate_override", return_value=True):
            with patch(
                "agents.recruitbot.bot.get_candidate_by_id",
                return_value=_make_prev_record(),
            ):
                import re as _re
                from agents.recruitbot.bot import _OVERRIDE_CMD
                m = _OVERRIDE_CMD.match("/override cand-1 Phù hợp Sau khi xem portfolio")
                await bot._handle_override_command(tc, m)

        full_reply = _collect_replies(tc)
        assert "override" in full_reply.lower() or "✅" in full_reply
        assert "Phù hợp" in full_reply

    @pytest.mark.asyncio
    async def test_override_unknown_id_gives_error(self, tmp_path, monkeypatch):
        """Unknown candidate_id should produce a clear error message."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        bot = RecruitBot()
        tc = _make_turn_context()
        tc.activity.text = "/override ghost-id Phù hợp"
        with patch("agents.recruitbot.bot.update_candidate_override", return_value=False):
            from agents.recruitbot.bot import _OVERRIDE_CMD
            m = _OVERRIDE_CMD.match("/override ghost-id Phù hợp")
            await bot._handle_override_command(tc, m)

        full_reply = _collect_replies(tc)
        assert "❌" in full_reply or "không tìm thấy" in full_reply.lower()


# ---------------------------------------------------------------------------
# T4 — Compliance check in /post command (tests added here)
# ---------------------------------------------------------------------------

class TestPostCommandComplianceCheck:
    @pytest.mark.asyncio
    async def test_discriminatory_jd_blocked(self):
        """JD with discriminatory language must be blocked, not sent to LLM."""
        from agents.recruitbot.compliance_checker import ComplianceError

        bot = RecruitBot()
        tc = _make_turn_context()

        with patch(
            "agents.recruitbot.bot.generate_posts",
            side_effect=ComplianceError([]),
        ):
            await bot._handle_post_command(tc, 1, "Ưu tiên nam dưới 30 tuổi, lập trình viên")

        full_reply = _collect_replies(tc)
        assert "vi phạm" in full_reply.lower() or "compliance" in full_reply.lower()

    @pytest.mark.asyncio
    async def test_clean_jd_proceeds_normally(self):
        """Clean JD should generate posts without compliance block."""
        from agents.recruitbot.post_drafter import PostDraftResult, LinkedInPost, RECOMMENDED_SCHEDULE

        bot = RecruitBot()
        tc = _make_turn_context()
        mock_result = PostDraftResult(
            posts=[LinkedInPost(body="NOIS hiring!", hashtags=["#NOIS"])],
            schedule=[RECOMMENDED_SCHEDULE[0]],
        )

        with patch("agents.recruitbot.bot.generate_posts", AsyncMock(return_value=mock_result)):
            await bot._handle_post_command(tc, 1, "Senior Backend Engineer JD content")

        full_reply = _collect_replies(tc)
        assert "NOIS hiring" in full_reply


# ---------------------------------------------------------------------------
# T5 — PDPA masking in CV screening
# ---------------------------------------------------------------------------

class TestPdpaMaskingInScreening:
    @pytest.mark.asyncio
    async def test_cv_with_cmnd_triggers_warning(self, tmp_path, monkeypatch):
        """CV containing CMND/CCCD numbers must trigger a PDPA warning to HR."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        mock_result = _make_scoring_result()
        bot = RecruitBot()
        tc = _make_turn_context()
        cv_with_pii = "Nguyen Van A\nCMND: 123456789\nEmail: a@example.com"

        with patch("agents.recruitbot.bot.score_cv", AsyncMock(return_value=mock_result)):
            with patch("agents.recruitbot.bot.find_duplicate", return_value=None):
                await bot._handle_cv_screening(tc, cv_with_pii, "cv.pdf", "BE-001", "conv-1")

        full_reply = _collect_replies(tc)
        assert "CMND" in full_reply or "mask" in full_reply.lower() or "⚠️" in full_reply

    @pytest.mark.asyncio
    async def test_cv_without_pii_no_warning(self, tmp_path, monkeypatch):
        """CV without CMND/passport should not trigger any PDPA warning."""
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        mock_result = _make_scoring_result()
        bot = RecruitBot()
        tc = _make_turn_context()
        clean_cv = "Nguyen Van A\nExperience: 5 years React developer\nEmail: a@example.com"

        with patch("agents.recruitbot.bot.score_cv", AsyncMock(return_value=mock_result)):
            with patch("agents.recruitbot.bot.find_duplicate", return_value=None):
                await bot._handle_cv_screening(tc, clean_cv, "cv.pdf", "BE-001", "conv-1")

        full_reply = _collect_replies(tc)
        assert "CMND" not in full_reply and "CCCD" not in full_reply and "hộ chiếu" not in full_reply
