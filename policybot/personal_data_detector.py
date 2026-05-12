"""Detect questions about user's own personal data (BR-13).

When `is_personal_data_question(text)` returns True, the bot MUST skip
the LLM call and escalate directly. This is a pre-LLM hard gate.

Strategy: match when a personal-data KEYWORD co-occurs with a POSSESSIVE
marker (in either order, anywhere in the text), UNLESS the sentence is
a hypothetical/policy question (contains "nếu", "giả sử", etc.).
"""
import re

POSSESSIVE = r"(của tôi|cua toi|tôi|toi)"
KEYWORDS = (
    r"(lương|luong|thu nhập|thu nhap|phụ cấp|phu cap|"
    r"phép|phep|nghỉ phép|nghi phep|"
    r"bhxh|bhyt|bảo hiểm|bao hiem|hợp đồng|hop dong)"
)

# Câu giả định / policy: người dùng dùng "tôi" như chủ thể giả định, không hỏi data cá nhân
_HYPOTHETICAL = re.compile(
    r"\b(nếu|neu|giả sử|gia su|trường hợp|truong hop|thử việc|thu viec"
    r"|giả định|gia dinh|ví dụ|vi du|như thế nào|nhu the nao)\b",
    re.IGNORECASE,
)

_PATTERN_KEYWORD_FIRST = re.compile(f"{KEYWORDS}.*{POSSESSIVE}", re.IGNORECASE)
_PATTERN_POSSESSIVE_FIRST = re.compile(f"{POSSESSIVE}.*{KEYWORDS}", re.IGNORECASE)


def is_personal_data_question(text: str) -> bool:
    """Return True if text matches a personal-data pattern (BR-13)."""
    if not text or not text.strip():
        return False
    normalized = text.strip()
    if _HYPOTHETICAL.search(normalized):
        return False
    return bool(
        _PATTERN_KEYWORD_FIRST.search(normalized)
        or _PATTERN_POSSESSIVE_FIRST.search(normalized)
    )
