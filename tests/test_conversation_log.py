"""Tests for in-memory conversation log."""
import pytest
from freezegun import freeze_time
from policybot.conversation_log import (
    add_entry,
    get_log,
    clear_log,
    format_log_for_ticket,
    ChatRole,
    sweep_expired,
)

# Modules to skip when freezegun walks sys.modules — these are lazy-loaded
# (transformers / torch family) and raise on dir() access during attribute scanning.
_FREEZE_IGNORE = [
    "transformers",
    "torch",
    "sentence_transformers",
    "chromadb",
    "opendataloader_pdf",
]


@pytest.fixture(autouse=True)
def isolate_conv():
    clear_log("test-conv")
    yield
    clear_log("test-conv")


def test_accepts_all_five_roles():
    add_entry("test-conv", "user", "Câu hỏi gốc")
    add_entry("test-conv", "clarify", "Tôi hiểu bạn đang hỏi về X. Đúng không?")
    add_entry("test-conv", "confirm", "Có")
    add_entry("test-conv", "answer", "Theo policy 03/2024...")
    add_entry("test-conv", "bot", "Bạn có muốn HR hỗ trợ không?")
    log = get_log("test-conv")
    assert len(log) == 5
    assert [e["role"] for e in log] == ["user", "clarify", "confirm", "answer", "bot"]


def test_format_log_for_ticket_labels_correctly():
    add_entry("test-conv", "user", "Nghỉ phép?")
    add_entry("test-conv", "clarify", "Tôi hiểu bạn đang hỏi về...")
    add_entry("test-conv", "confirm", "Có")
    add_entry("test-conv", "answer", "Theo policy...")
    formatted = format_log_for_ticket("test-conv")
    assert "Nhân viên: Nghỉ phép?" in formatted
    assert "PolicyBot (clarify): Tôi hiểu bạn đang hỏi về..." in formatted
    assert "Nhân viên (confirm): Có" in formatted
    assert "PolicyBot (answer): Theo policy..." in formatted


def test_returns_placeholder_when_no_entries():
    assert format_log_for_ticket("empty-conv") == "(Không có lịch sử trò chuyện)"


def test_caps_entries_at_100():
    for i in range(105):
        add_entry("test-conv", "user", f"msg {i}")
    log = get_log("test-conv")
    assert len(log) == 100
    assert log[0]["text"] == "msg 5"
    assert log[99]["text"] == "msg 104"


def test_sweep_drops_conversations_older_than_24h():
    with freeze_time("2026-05-11 10:00:00", ignore=_FREEZE_IGNORE):
        add_entry("test-conv", "user", "old")
    with freeze_time("2026-05-12 10:00:01", ignore=_FREEZE_IGNORE):
        sweep_expired()
    assert get_log("test-conv") == []


def test_sweep_keeps_recent_conversations():
    with freeze_time("2026-05-11 10:00:00", ignore=_FREEZE_IGNORE):
        add_entry("test-conv", "user", "recent")
    with freeze_time("2026-05-11 23:59:00", ignore=_FREEZE_IGNORE):
        sweep_expired()
    assert len(get_log("test-conv")) == 1
