"""Tests for post_store — JSONL post log."""
import json
from datetime import date

import pytest

from agents.recruitbot.post_store import PostRecord, log_post, get_posts_for_date


def _make_record(**kwargs) -> PostRecord:
    defaults = dict(
        post_id="post-001",
        job_id="BE-001",
        title="Senior Backend Engineer at NOIS",
        created_at="2026-05-18T08:00:00+00:00",
        status="draft",
        char_count=280,
    )
    defaults.update(kwargs)
    return PostRecord(**defaults)


class TestLogPost:
    def test_log_creates_jsonl_file(self, tmp_path, monkeypatch):
        monkeypatch.setenv("POST_STORE_DIR", str(tmp_path))
        log_post(_make_record())
        files = list(tmp_path.glob("posts-*.jsonl"))
        assert len(files) == 1

    def test_log_appends_multiple(self, tmp_path, monkeypatch):
        monkeypatch.setenv("POST_STORE_DIR", str(tmp_path))
        log_post(_make_record(post_id="p1"))
        log_post(_make_record(post_id="p2"))
        records = get_posts_for_date(date(2026, 5, 18))
        assert len(records) == 2
        ids = {r.post_id for r in records}
        assert ids == {"p1", "p2"}

    def test_log_record_fields_persisted(self, tmp_path, monkeypatch):
        monkeypatch.setenv("POST_STORE_DIR", str(tmp_path))
        log_post(_make_record(job_id="FE-002", char_count=350))
        records = get_posts_for_date(date(2026, 5, 18))
        assert records[0].job_id == "FE-002"
        assert records[0].char_count == 350
        assert records[0].status == "draft"


class TestGetPostsForDate:
    def test_missing_date_returns_empty(self, tmp_path, monkeypatch):
        monkeypatch.setenv("POST_STORE_DIR", str(tmp_path))
        result = get_posts_for_date(date(2000, 1, 1))
        assert result == []
