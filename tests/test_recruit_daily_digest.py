"""Tests for daily_digest — text generation."""
import pytest
from agents.recruitbot.candidate_store import CandidateRecord
from agents.recruitbot.daily_digest import build_digest


def _rec(name, classification, score, job_id="BE-001", salary=""):
    return CandidateRecord(
        candidate_id="x",
        job_id=job_id,
        candidate_name=name,
        candidate_email="",
        candidate_phone="",
        total_score=score,
        classification=classification,
        summary=f"Summary for {name}",
        salary_suggestion=salary,
        scoring_detail={},
        source="upload",
        received_at="2026-05-14T08:00:00+00:00",
        cv_filename="cv.pdf",
    )


class TestBuildDigest:
    def test_empty_list(self):
        result = build_digest([])
        assert "Không có hồ sơ" in result

    def test_counts_each_group(self):
        candidates = [
            _rec("A", "Phù hợp", 80),
            _rec("B", "Cần xem xét", 60),
            _rec("C", "Không phù hợp", 40),
        ]
        result = build_digest(candidates)
        assert "Phù hợp: **1**" in result
        assert "Cần xem xét: **1**" in result
        assert "Không phù hợp: **1**" in result

    def test_phu_hop_shows_salary_when_present(self):
        result = build_digest([_rec("Nam", "Phù hợp", 80, salary="18-24 trieu")])
        assert "18-24 trieu" in result

    def test_phu_hop_omits_salary_when_empty(self):
        result = build_digest([_rec("Lan", "Phù hợp", 80, salary="")])
        assert "Luong tham khao" not in result and "Lương tham khảo" not in result

    def test_all_classifications_present(self):
        candidates = [
            _rec("A", "Phù hợp", 80),
            _rec("B", "Cần xem xét", 60),
            _rec("C", "Không phù hợp", 40),
        ]
        result = build_digest(candidates)
        assert "A" in result
        assert "B" in result
        assert "C" in result

    def test_total_count_shown(self):
        candidates = [_rec(f"C{i}", "Cần xem xét", 60) for i in range(5)]
        result = build_digest(candidates)
        assert "**5**" in result
