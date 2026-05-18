"""Tests for candidate_store — JSONL persistence + duplicate detection."""
import json
from datetime import date, timedelta
import pytest
from agents.recruitbot.candidate_store import (
    CandidateRecord,
    save_candidate,
    get_candidates_for_date,
    find_duplicate,
    get_candidate_by_id,
    update_candidate_override,
)


def _make_record(**kwargs) -> CandidateRecord:
    defaults = dict(
        candidate_id="uuid-001",
        job_id="BE-001",
        candidate_name="Nguyen Van A",
        candidate_email="a@example.com",
        candidate_phone="0901234567",
        total_score=76.0,
        classification="Phù hợp",
        summary="Good candidate",
        salary_suggestion="18-24 trieu",
        scoring_detail={},
        source="upload",
        received_at="2026-05-14T08:00:00+00:00",
        cv_filename="cv.pdf",
    )
    defaults.update(kwargs)
    return CandidateRecord(**defaults)


class TestSaveAndLoad:
    def test_saves_and_loads(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        rec = _make_record()
        save_candidate(rec)
        loaded = get_candidates_for_date(date(2026, 5, 14))
        assert len(loaded) == 1
        assert loaded[0].candidate_name == "Nguyen Van A"

    def test_appends_multiple(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        save_candidate(_make_record(candidate_id="1", candidate_name="A"))
        save_candidate(_make_record(candidate_id="2", candidate_name="B"))
        loaded = get_candidates_for_date(date(2026, 5, 14))
        assert len(loaded) == 2

    def test_missing_date_returns_empty(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        result = get_candidates_for_date(date(2000, 1, 1))
        assert result == []


class TestFindDuplicate:
    def test_finds_recent_duplicate(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(received_at=today_iso))
        result = find_duplicate("a@example.com", days=7)
        assert result is not None
        assert result.candidate_email == "a@example.com"

    def test_no_duplicate_for_different_email(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(received_at=today_iso))
        assert find_duplicate("other@example.com", days=7) is None

    def test_case_insensitive_email(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(candidate_email="A@Example.COM", received_at=today_iso))
        assert find_duplicate("a@example.com", days=7) is not None


class TestGetCandidateById:
    def test_finds_by_id(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(candidate_id="target-id", received_at=today_iso))
        result = get_candidate_by_id("target-id", days=7)
        assert result is not None
        assert result.candidate_id == "target-id"

    def test_returns_none_for_unknown_id(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        result = get_candidate_by_id("no-such-id", days=7)
        assert result is None

    def test_finds_across_multiple_records(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(candidate_id="id-1", candidate_name="A", received_at=today_iso))
        save_candidate(_make_record(candidate_id="id-2", candidate_name="B", received_at=today_iso))
        result = get_candidate_by_id("id-2", days=7)
        assert result is not None
        assert result.candidate_name == "B"


class TestUpdateCandidateOverride:
    def test_override_updates_record(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(candidate_id="ov-id", received_at=today_iso))
        ok = update_candidate_override("ov-id", "Phù hợp", "Sau khi xem portfolio", days=7)
        assert ok is True
        rec = get_candidate_by_id("ov-id", days=7)
        assert rec is not None
        assert rec.hr_overridden is True
        assert rec.override_classification == "Phù hợp"
        assert rec.override_reason == "Sau khi xem portfolio"

    def test_override_returns_false_for_unknown_id(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        ok = update_candidate_override("ghost-id", "Phù hợp", "", days=7)
        assert ok is False

    def test_override_preserves_other_records(self, tmp_path, monkeypatch):
        monkeypatch.setenv("CANDIDATE_STORE_DIR", str(tmp_path))
        today_iso = date.today().isoformat() + "T08:00:00+00:00"
        save_candidate(_make_record(candidate_id="keep-1", candidate_name="Alice", received_at=today_iso))
        save_candidate(_make_record(candidate_id="update-me", candidate_name="Bob", received_at=today_iso))
        update_candidate_override("update-me", "Không phù hợp", "Missing skills", days=7)
        others = [r for r in get_candidates_for_date(date.today()) if r.candidate_id == "keep-1"]
        assert len(others) == 1
        assert others[0].hr_overridden is False
