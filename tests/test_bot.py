"""Tests for PolicyBot pure helpers."""
import pytest
from agents.policybot.bot import (
    parse_llm_reply,
    normalize_confirm_input,
    build_llm_history,
)


class TestParseLlmReply:
    def test_no_marker_returns_answer(self):
        r = parse_llm_reply("Chào bạn! Mình có thể giúp gì?")
        assert r["action"] == "ANSWER"
        assert r["body"] == "Chào bạn! Mình có thể giúp gì?"

    def test_marker_at_end_returns_escalate(self):
        r = parse_llm_reply("Tôi không tìm thấy thông tin này. Bạn có muốn gửi HR không?<!--ESCALATE-->")
        assert r["action"] == "ESCALATE"
        assert r["body"] == "Tôi không tìm thấy thông tin này. Bạn có muốn gửi HR không?"

    def test_marker_strips_cleanly_no_trailing_whitespace_in_body(self):
        r = parse_llm_reply("Câu hỏi vượt phạm vi.<!--ESCALATE-->")
        assert r["body"] == "Câu hỏi vượt phạm vi."

    def test_marker_with_trailing_newline(self):
        r = parse_llm_reply("Gửi HR nhé?<!--ESCALATE-->\n")
        assert r["action"] == "ESCALATE"
        assert r["body"] == "Gửi HR nhé?"

    def test_multiple_markers_all_stripped(self):
        r = parse_llm_reply("Text.<!--ESCALATE-->Extra.<!--ESCALATE-->")
        assert r["action"] == "ESCALATE"
        assert "<!--ESCALATE-->" not in r["body"]

    def test_no_marker_strips_whitespace(self):
        r = parse_llm_reply("  Câu trả lời.  ")
        assert r["action"] == "ANSWER"
        assert r["body"] == "Câu trả lời."

    def test_empty_string_returns_answer(self):
        r = parse_llm_reply("")
        assert r["action"] == "ANSWER"
        assert r["body"] == ""

    def test_marker_only_returns_empty_body(self):
        r = parse_llm_reply("<!--ESCALATE-->")
        assert r["action"] == "ESCALATE"
        assert r["body"] == ""


class TestNormalizeConfirmInput:
    def test_yes_like(self):
        assert normalize_confirm_input("Có") == "yes"
        assert normalize_confirm_input("co") == "yes"
        assert normalize_confirm_input("OK") == "yes"
        assert normalize_confirm_input("đồng ý") == "yes"
        assert normalize_confirm_input("yes") == "yes"

    def test_no_like(self):
        assert normalize_confirm_input("Không") == "no"
        assert normalize_confirm_input("khong") == "no"
        assert normalize_confirm_input("no") == "no"
        assert normalize_confirm_input("huỷ") == "no"

    def test_skip_like(self):
        assert normalize_confirm_input("bỏ qua") == "skip"
        assert normalize_confirm_input("bo qua") == "skip"
        assert normalize_confirm_input("skip") == "skip"

    def test_other(self):
        assert normalize_confirm_input("Đại loại đúng") == "other"
        assert normalize_confirm_input("không phải, ý tôi là...") == "other"


class TestBuildLlmHistory:
    def test_user_and_confirm_to_user(self):
        history = build_llm_history([
            {"role": "user", "text": "Câu hỏi đầu"},
            {"role": "confirm", "text": "Có"},
        ])
        assert history == [
            {"role": "user", "content": "Câu hỏi đầu"},
            {"role": "user", "content": "Có"},
        ]

    def test_bot_clarify_answer_to_assistant(self):
        history = build_llm_history([
            {"role": "bot", "text": "[CLARIFY]Bạn hỏi gì?"},
            {"role": "clarify", "text": "Diễn đạt lại"},
            {"role": "answer", "text": "Đây là câu trả lời."},
        ])
        assert all(h["role"] == "assistant" for h in history)
        assert [h["content"] for h in history] == [
            "[CLARIFY]Bạn hỏi gì?",
            "Diễn đạt lại",
            "Đây là câu trả lời.",
        ]

    def test_preserves_order(self):
        history = build_llm_history([
            {"role": "user", "text": "q1"},
            {"role": "bot", "text": "a1"},
            {"role": "user", "text": "q2"},
            {"role": "bot", "text": "a2"},
        ])
        assert len(history) == 4
        assert history[0] == {"role": "user", "content": "q1"}
        assert history[3] == {"role": "assistant", "content": "a2"}

    def test_empty_input(self):
        assert build_llm_history([]) == []
