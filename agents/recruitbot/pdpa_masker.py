"""Mask sensitive PII (CMND/CCCD/passport) from CV text before storage (FR-14, NFR-5)."""
import re

_PATTERNS: list[tuple[re.Pattern, str]] = [
    # CMND — old 9-digit format
    (re.compile(r"\b\d{9}\b"), "[CMND-MASKED]"),
    # CCCD — new 12-digit format
    (re.compile(r"\b\d{12}\b"), "[CCCD-MASKED]"),
    # Vietnamese passport: 1 uppercase letter + 7 or 8 digits (e.g. B1234567)
    (re.compile(r"\b[A-Z]\d{7,8}\b"), "[PASSPORT-MASKED]"),
]


def mask_pii(text: str) -> tuple[str, bool]:
    """Return (masked_text, was_modified).

    Replaces CMND, CCCD, and passport numbers with redaction tokens.
    """
    modified = False
    for pattern, replacement in _PATTERNS:
        new_text, count = pattern.subn(replacement, text)
        if count:
            text = new_text
            modified = True
    return text, modified
