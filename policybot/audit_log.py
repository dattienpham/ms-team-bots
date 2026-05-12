"""Append-only JSONL audit log for escalation events.

File-per-day rotation (UTC date). Retention managed externally.
"""
import json
import os
from pathlib import Path
from typing import TypedDict


class EscalationLogEntry(TypedDict, total=False):
    timestamp: str  # ISO 8601
    conversationId: str
    userName: str
    originalQuestion: str
    clarifiedIntent: str
    finalAnswer: str
    escalated: bool
    ticketId: str  # optional


def _log_dir() -> Path:
    return Path(os.getenv("AUDIT_LOG_DIR", "./logs/escalations"))


def _daily_filename(iso_timestamp: str) -> str:
    return f"{iso_timestamp[:10]}.jsonl"


async def write_escalation_log(entry: EscalationLogEntry) -> None:
    """Append one entry as a JSONL line to today's file (UTC date)."""
    directory = _log_dir()
    directory.mkdir(parents=True, exist_ok=True)
    file_path = directory / _daily_filename(entry["timestamp"])
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    # File append is sync but small; OK to call from async — fast and infrequent
    with file_path.open("a", encoding="utf-8") as f:
        f.write(line)
