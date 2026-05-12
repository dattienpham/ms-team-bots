"""Per-conversation in-memory chat log.

Roles: user / bot / clarify / confirm / answer.
TTL 24h, max 100 entries per conversation.
"""
from datetime import datetime, timezone
from typing import Literal, TypedDict
from zoneinfo import ZoneInfo

ChatRole = Literal["user", "bot", "clarify", "confirm", "answer"]

MAX_ENTRIES_PER_CONVERSATION = 100
CONVERSATION_TTL_SECONDS = 24 * 60 * 60


class ChatEntry(TypedDict):
    role: ChatRole
    text: str
    timestamp: datetime


_logs: dict[str, list[ChatEntry]] = {}


def add_entry(conversation_id: str, role: ChatRole, text: str) -> None:
    """Append entry; prune oldest if over MAX_ENTRIES_PER_CONVERSATION."""
    entries = _logs.setdefault(conversation_id, [])
    entries.append({"role": role, "text": text, "timestamp": datetime.now(timezone.utc)})
    if len(entries) > MAX_ENTRIES_PER_CONVERSATION:
        del entries[: len(entries) - MAX_ENTRIES_PER_CONVERSATION]


def get_log(conversation_id: str) -> list[ChatEntry]:
    return _logs.get(conversation_id, [])


def clear_log(conversation_id: str) -> None:
    _logs.pop(conversation_id, None)


def sweep_expired() -> None:
    """Drop conversations idle longer than CONVERSATION_TTL_SECONDS.

    Call this periodically (vd: aiohttp background task) — not auto-scheduled here.
    """
    now = datetime.now(timezone.utc)
    expired: list[str] = []
    for cid, entries in _logs.items():
        if not entries:
            expired.append(cid)
            continue
        last = entries[-1]["timestamp"]
        if (now - last).total_seconds() > CONVERSATION_TTL_SECONDS:
            expired.append(cid)
    for cid in expired:
        del _logs[cid]


_LABELS: dict[ChatRole, str] = {
    "user": "Nhân viên",
    "confirm": "Nhân viên (confirm)",
    "bot": "PolicyBot",
    "clarify": "PolicyBot (clarify)",
    "answer": "PolicyBot (answer)",
}


def format_log_for_ticket(conversation_id: str) -> str:
    """Render conversation log for inclusion in HR ticket email."""
    entries = get_log(conversation_id)
    if not entries:
        return "(Không có lịch sử trò chuyện)"
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    lines = []
    for e in entries:
        local = e["timestamp"].astimezone(tz)
        ts = local.strftime("%d/%m/%Y, %H:%M:%S")
        lines.append(f"[{ts}] {_LABELS[e['role']]}: {e['text']}")
    return "\n".join(lines)
