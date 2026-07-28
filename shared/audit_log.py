"""Append-only JSONL audit log for escalation events.

File-per-day rotation (UTC date). Retention managed externally.
"""
import asyncio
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


def _write_sync(file_path: Path, line: str) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("a", encoding="utf-8") as f:
        f.write(line)


async def write_escalation_log(entry: EscalationLogEntry) -> None:
    """Append one entry as a JSONL line to today's file (UTC date)."""
    file_path = _log_dir() / _daily_filename(entry["timestamp"])
    line = json.dumps(entry, ensure_ascii=False) + "\n"
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _write_sync, file_path, line)
