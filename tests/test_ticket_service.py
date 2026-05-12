"""Tests for HR ticket email rendering (no live SMTP)."""
import pytest
from policybot.ticket_service import build_ticket_html, TicketInfo


def _base_ticket() -> TicketInfo:
    return {
        "conversationId": "conv-1",
        "userName": "Nguyễn Văn A",
        "userQuestion": "WFH dài hạn từ Đà Lạt?",
        "botReply": "Không tìm thấy trong tài liệu",
    }


def test_renders_without_clarified_intent():
    html = build_ticket_html(_base_ticket())
    assert "Nguyễn Văn A" in html
    assert "WFH dài hạn từ Đà Lạt?" in html
    assert "Không tìm thấy trong tài liệu" in html
    assert "Intent đã clarify" not in html


def test_renders_with_clarified_intent():
    ticket = _base_ticket()
    ticket["clarifiedIntent"] = "chính sách work-from-home dài hạn"
    html = build_ticket_html(ticket)
    assert "Intent đã clarify" in html
    assert "chính sách work-from-home dài hạn" in html


def test_escapes_html_in_every_field():
    ticket = _base_ticket()
    ticket["userName"] = "<script>alert(1)</script>"
    ticket["clarifiedIntent"] = '"injection<>&'
    html = build_ticket_html(ticket)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "&quot;injection&lt;&gt;&amp;" in html


def test_includes_conversation_log_section_when_provided():
    html = build_ticket_html(_base_ticket(), conversation_log="line1\nline2")
    assert "Lịch sử trò chuyện đầy đủ" in html
    assert "line1\nline2" in html


def test_omits_log_section_when_log_empty():
    html = build_ticket_html(_base_ticket())
    assert "Lịch sử trò chuyện đầy đủ" not in html
