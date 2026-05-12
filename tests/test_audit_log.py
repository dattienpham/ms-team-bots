"""Tests for JSONL escalation audit log."""
import json
import os
from pathlib import Path
import pytest
from policybot.audit_log import write_escalation_log, EscalationLogEntry


TEST_LOG_DIR = Path.cwd() / ".tmp-test-logs"


@pytest.fixture(autouse=True)
def isolate_logs(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG_DIR", str(TEST_LOG_DIR))
    if TEST_LOG_DIR.exists():
        for f in TEST_LOG_DIR.iterdir():
            f.unlink()
        TEST_LOG_DIR.rmdir()
    yield
    if TEST_LOG_DIR.exists():
        for f in TEST_LOG_DIR.iterdir():
            f.unlink()
        TEST_LOG_DIR.rmdir()


async def test_appends_entry_as_jsonl():
    entry: EscalationLogEntry = {
        "timestamp": "2026-05-11T10:00:00.000Z",
        "conversationId": "conv-1",
        "userName": "Nguyễn Văn A",
        "originalQuestion": "WFH dài hạn?",
        "clarifiedIntent": "chính sách WFH dài hạn",
        "finalAnswer": "Không tìm thấy...",
        "escalated": True,
        "ticketId": "ticket-123",
    }
    await write_escalation_log(entry)
    file = TEST_LOG_DIR / "2026-05-11.jsonl"
    content = file.read_text(encoding="utf-8")
    lines = content.strip().split("\n")
    assert len(lines) == 1
    assert json.loads(lines[0]) == entry


async def test_appends_multiple_entries_same_day():
    await write_escalation_log({
        "timestamp": "2026-05-11T10:00:00.000Z",
        "conversationId": "conv-1",
        "userName": "A",
        "originalQuestion": "q1",
        "clarifiedIntent": "i1",
        "finalAnswer": "a1",
        "escalated": True,
    })
    await write_escalation_log({
        "timestamp": "2026-05-11T11:00:00.000Z",
        "conversationId": "conv-2",
        "userName": "B",
        "originalQuestion": "q2",
        "clarifiedIntent": "i2",
        "finalAnswer": "a2",
        "escalated": False,
    })
    file = TEST_LOG_DIR / "2026-05-11.jsonl"
    lines = file.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    assert json.loads(lines[0])["conversationId"] == "conv-1"
    assert json.loads(lines[1])["conversationId"] == "conv-2"


async def test_uses_utc_date_for_filename():
    await write_escalation_log({
        "timestamp": "2026-05-11T23:30:00.000Z",
        "conversationId": "conv-1",
        "userName": "A",
        "originalQuestion": "q",
        "clarifiedIntent": "i",
        "finalAnswer": "a",
        "escalated": False,
    })
    await write_escalation_log({
        "timestamp": "2026-05-12T00:30:00.000Z",
        "conversationId": "conv-2",
        "userName": "B",
        "originalQuestion": "q",
        "clarifiedIntent": "i",
        "finalAnswer": "a",
        "escalated": False,
    })
    files = sorted(p.name for p in TEST_LOG_DIR.iterdir())
    assert files == ["2026-05-11.jsonl", "2026-05-12.jsonl"]


async def test_creates_dir_if_missing():
    if TEST_LOG_DIR.exists():
        for f in TEST_LOG_DIR.iterdir():
            f.unlink()
        TEST_LOG_DIR.rmdir()
    await write_escalation_log({
        "timestamp": "2026-05-11T10:00:00.000Z",
        "conversationId": "conv-1",
        "userName": "A",
        "originalQuestion": "q",
        "clarifiedIntent": "i",
        "finalAnswer": "a",
        "escalated": False,
    })
    assert TEST_LOG_DIR.is_dir()
