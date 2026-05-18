"""Keyword-based compliance check for recruitment content (FR-7, BR-4)."""
import re
from dataclasses import dataclass


@dataclass
class ComplianceViolation:
    label: str
    matched_text: str


class ComplianceError(Exception):
    def __init__(self, violations: list[ComplianceViolation]) -> None:
        self.violations = violations
        super().__init__(f"{len(violations)} compliance violation(s) detected")


# Patterns: (compiled_regex, human-readable label)
_RULES: list[tuple[re.Pattern, str]] = [
    (
        re.compile(
            r"(?:ưu tiên|yêu cầu|chỉ nhận|only)\s+(?:nam|nữ|female|male)",
            re.IGNORECASE,
        ),
        "Phân biệt giới tính",
    ),
    (
        re.compile(
            r"(?:dưới|trên|under|over)\s+\d+\s*(?:tuổi|years?\b)",
            re.IGNORECASE,
        ),
        "Phân biệt độ tuổi",
    ),
    (
        re.compile(
            r"\b(?:thiên chúa giáo|phật giáo|hồi giáo|christian|muslim|buddhist)\b",
            re.IGNORECASE,
        ),
        "Phân biệt tôn giáo",
    ),
    (
        re.compile(
            r"\b(?:kinh|thượng|tày|nùng|mường|khmer)\b.*(?:ưu tiên|prefer|only)",
            re.IGNORECASE,
        ),
        "Phân biệt dân tộc",
    ),
]


def check_compliance(text: str) -> list[ComplianceViolation]:
    """Return list of violations; empty list means text is clean."""
    violations: list[ComplianceViolation] = []
    for pattern, label in _RULES:
        for match in pattern.finditer(text):
            violations.append(ComplianceViolation(label=label, matched_text=match.group()))
    return violations
