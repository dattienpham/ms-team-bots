"""Tests for PolicyBot pure helpers."""
import pytest
from policybot.bot import (
    parse_llm_reply,
    normalize_confirm_input,
    build_llm_history,
)


class TestParseLlmReply:
    def test_parses_answer_tag(self):
        r = parse_llm_reply("[ANSWER]Chào bạn!")
        assert r["action"] == "ANSWER"
        assert r["body"] == "Chào bạn!"

    def test_parses_clarify_tag(self):
        r = parse_llm_reply("[CLARIFY]Bạn đang hỏi về BHYT hay BHXH?")
        assert r["action"] == "CLARIFY"
        assert r["body"] == "Bạn đang hỏi về BHYT hay BHXH?"

    def test_parses_confirm_tag(self):
        r = parse_llm_reply("[CONFIRM]Tôi hiểu bạn đang hỏi về thai sản. Đúng không?")
        assert r["action"] == "CONFIRM"
        assert r["body"] == "Tôi hiểu bạn đang hỏi về thai sản. Đúng không?"

    def test_parses_escalate_tag(self):
        r = parse_llm_reply("[ESCALATE]Câu hỏi vượt phạm vi tài liệu.")
        assert r["action"] == "ESCALATE"
        assert r["body"] == "Câu hỏi vượt phạm vi tài liệu."

    def test_defaults_to_answer_when_no_tag(self):
        r = parse_llm_reply("Đây là câu trả lời không có tag.")
        assert r["action"] == "ANSWER"
        assert r["body"] == "Đây là câu trả lời không có tag."

    def test_handles_leading_whitespace(self):
        r = parse_llm_reply("  \n  [ANSWER]Trả lời sau whitespace.")
        assert r["action"] == "ANSWER"
        assert r["body"] == "Trả lời sau whitespace."

    def test_is_case_insensitive(self):
        r = parse_llm_reply("[answer]chào")
        assert r["action"] == "ANSWER"
        assert r["body"] == "chào"

    def test_strips_body_whitespace(self):
        r = parse_llm_reply("[CLARIFY]   hỏi gì đó   ")
        assert r["body"] == "hỏi gì đó"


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
