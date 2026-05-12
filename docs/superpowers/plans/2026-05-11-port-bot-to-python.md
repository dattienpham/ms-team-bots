# Port PolicyBot TS → Python Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port toàn bộ PolicyBot từ TypeScript (`C:\code\teams-bot`) sang Python (`C:\code\internal-chatbot-ms-team`), giữ nguyên feature set (LLM-driven tag routing, escalation, audit log, SMTP ticket, BR-13 personal data hard-block). Không bao gồm PDF search — feature đó để plan riêng sau.

**Architecture:** Sử dụng `botbuilder-python` SDK (Microsoft official) + `aiohttp` web server làm bot host. LLM client dùng `anthropic` SDK Python qua proxy. State machine, parser, và toàn bộ business logic giữ nguyên 1-1 với TS version. Module layout song song với TS source để dễ cross-reference.

**Tech Stack:**
- Python 3.11+ (3.12 preferred)
- `botbuilder-core` 4.16+ (Bot Framework Python SDK)
- `aiohttp` (async HTTP server)
- `anthropic` 0.30+ (LLM client)
- `aiosmtplib` (async SMTP)
- `python-dotenv` (env vars)
- `pytest` + `pytest-asyncio` (testing)
- `uv` (package manager — fast pip replacement)

---

## Cross-reference với TS source

| TS file | Python file | Status |
| ---------------------------- | ---------------------------- | -------- |
| `src/aiqClient.ts`           | `policybot/anthropic_client.py` | Port |
| `src/bot.ts`                 | `policybot/bot.py`              | Port |
| `src/conversationLog.ts`     | `policybot/conversation_log.py` | Port |
| `src/personalDataDetector.ts`| `policybot/personal_data_detector.py` | Port |
| `src/auditLog.ts`            | `policybot/audit_log.py`        | Port |
| `src/ticketService.ts`       | `policybot/ticket_service.py`   | Port |
| `src/welcomeMessage.ts`      | `policybot/welcome_message.py`  | Port (copy text) |
| `src/index.ts`               | `policybot/app.py`              | Rewrite (aiohttp) |
| `src/cli.ts`                 | `policybot/cli.py`              | Rewrite |
| `prompts/policy-bot-system.md` | `prompts/policy-bot-system.md` | Copy as-is |
| `manifest/`                  | `manifest/`                     | Copy as-is |
| `tests/*.test.ts`            | `tests/test_*.py`               | Port core tests |

---

## File Structure (Python project)

```
C:\code\internal-chatbot-ms-team\
├── pyproject.toml                          # Project + deps via uv
├── uv.lock                                  # Lock file (generated)
├── .env.example                             # Env var template
├── .gitignore                               # Python gitignore
├── README.md                                # Setup + run instructions
├── prompts\
│   └── policy-bot-system.md                # System prompt (copied)
├── manifest\
│   ├── manifest.json
│   ├── color.png
│   └── outline.png
├── policybot\                              # Main package
│   ├── __init__.py
│   ├── anthropic_client.py                 # LLM client
│   ├── audit_log.py                        # JSONL escalation log
│   ├── bot.py                              # State machine
│   ├── conversation_log.py                 # In-memory chat log
│   ├── personal_data_detector.py           # BR-13 regex gate
│   ├── ticket_service.py                   # SMTP email sender
│   ├── welcome_message.py                  # Welcome string
│   ├── app.py                              # aiohttp server entrypoint
│   └── cli.py                              # Local CLI tester
├── tests\
│   ├── __init__.py
│   ├── test_personal_data_detector.py
│   ├── test_conversation_log.py
│   ├── test_audit_log.py
│   ├── test_anthropic_client.py
│   ├── test_ticket_service.py
│   └── test_bot.py
├── logs\                                    # gitignored (audit logs)
└── docs\
    └── superpowers\
        └── plans\
            └── 2026-05-11-port-bot-to-python.md  # this file
```

---

## Task 1: Project setup

**Files:**
- Create: `C:\code\internal-chatbot-ms-team\pyproject.toml`
- Create: `C:\code\internal-chatbot-ms-team\.gitignore`
- Create: `C:\code\internal-chatbot-ms-team\.env.example`
- Create: `C:\code\internal-chatbot-ms-team\policybot\__init__.py`
- Create: `C:\code\internal-chatbot-ms-team\tests\__init__.py`

- [ ] **Step 1.1: Verify uv is installed**

Run:
```bash
uv --version
```

Expected: prints version (vd: `uv 0.5.x`). Nếu chưa có → cài bằng:
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

- [ ] **Step 1.2: Create `pyproject.toml`**

```toml
[project]
name = "policybot"
version = "0.1.0"
description = "Internal Policy Chatbot for MS Teams (Python port from TS v0.3)"
requires-python = ">=3.11"
dependencies = [
    "botbuilder-core>=4.16.0",
    "botbuilder-schema>=4.16.0",
    "aiohttp>=3.9.0",
    "anthropic>=0.30.0",
    "aiosmtplib>=3.0.0",
    "python-dotenv>=1.0.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "pytest-cov>=5.0.0",
    "freezegun>=1.4.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = ["test_*.py"]

[tool.coverage.run]
source = ["policybot"]
omit = ["policybot/app.py", "policybot/cli.py"]
```

- [ ] **Step 1.3: Create `.gitignore`**

```
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
.venv/
venv/
env/
*.egg-info/
.pytest_cache/
.coverage
htmlcov/
.uv_cache/

# Env
.env

# Audit logs
logs/

# IDE
.vscode/
.idea/
```

- [ ] **Step 1.4: Create `.env.example`**

```bash
# Bot Framework (Microsoft Azure Bot Service)
MICROSOFT_APP_ID=
MICROSOFT_APP_PASSWORD=
MICROSOFT_APP_TENANT_ID=
MICROSOFT_APP_TYPE=MultiTenant

# Server
PORT=3978

# Anthropic LLM (via proxy)
ANTHROPIC_BASE_URL=
ANTHROPIC_AUTH_TOKEN=
ANTHROPIC_DEFAULT_SONNET_MODEL=claude-sonnet-4-6
ANTHROPIC_TIMEOUT_MS=30000
LLM_MAX_TOKENS=4096

# System prompt path (default: prompts/policy-bot-system.md)
POLICY_BOT_SYSTEM_PROMPT_FILE=

# SMTP for HR ticket email
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASS=
HR_EMAIL=

# Audit log
AUDIT_LOG_DIR=./logs/escalations
```

- [ ] **Step 1.5: Create empty package init files**

`policybot/__init__.py`:
```python
"""PolicyBot — Internal Policy Chatbot for MS Teams."""
__version__ = "0.1.0"
```

`tests/__init__.py`: empty file.

- [ ] **Step 1.6: Init venv + install deps**

```bash
cd C:/code/internal-chatbot-ms-team
uv sync
```

Expected: `.venv/` created, deps installed, `uv.lock` generated.

- [ ] **Step 1.7: Verify pytest runs (no tests yet)**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest
```

Expected: `no tests ran` — OK. KHÔNG được fail với module/config error.

---

## Task 2: Copy static assets (prompts + manifest)

**Files:**
- Copy: `prompts/policy-bot-system.md` (từ TS repo)
- Copy: `manifest/manifest.json`, `manifest/color.png`, `manifest/outline.png` (từ TS repo)

- [ ] **Step 2.1: Copy system prompt**

```bash
mkdir -p "/c/code/internal-chatbot-ms-team/prompts"
cp "/c/code/teams-bot/prompts/policy-bot-system.md" "/c/code/internal-chatbot-ms-team/prompts/policy-bot-system.md"
```

Verify file size > 4000 bytes (~ 4594 chars).

- [ ] **Step 2.2: Copy manifest folder**

```bash
mkdir -p "/c/code/internal-chatbot-ms-team/manifest"
cp "/c/code/teams-bot/manifest/manifest.json" "/c/code/internal-chatbot-ms-team/manifest/"
cp "/c/code/teams-bot/manifest/color.png" "/c/code/internal-chatbot-ms-team/manifest/"
cp "/c/code/teams-bot/manifest/outline.png" "/c/code/internal-chatbot-ms-team/manifest/"
```

Verify 3 file copied.

---

## Task 3: Port `personal_data_detector.py` (TDD)

**Files:**
- Create: `tests/test_personal_data_detector.py`
- Create: `policybot/personal_data_detector.py`

- [ ] **Step 3.1: Write failing tests**

Create `tests/test_personal_data_detector.py`:

```python
"""Tests for BR-13 personal data hard-block gate."""
import pytest
from policybot.personal_data_detector import is_personal_data_question


class TestIsPersonalDataQuestion:
    def test_own_salary_questions(self):
        assert is_personal_data_question("Lương của tôi tháng này bao nhiêu?") is True
        assert is_personal_data_question("lương cá nhân của tôi") is True

    def test_own_leave_balance(self):
        assert is_personal_data_question("Tôi còn bao nhiêu ngày phép?") is True
        assert is_personal_data_question("Phép của tôi còn lại bao nhiêu") is True

    def test_own_insurance_and_contract(self):
        assert is_personal_data_question("BHXH của tôi đóng được mấy tháng") is True
        assert is_personal_data_question("Hợp đồng của tôi hết hạn khi nào") is True

    def test_general_policy_questions_pass_through(self):
        assert is_personal_data_question("Quy định nghỉ phép thường niên") is False
        assert is_personal_data_question("Mức lương Junior là bao nhiêu") is False
        assert is_personal_data_question("Công ty đóng BHXH thế nào") is False

    def test_case_insensitive_and_no_diacritic(self):
        assert is_personal_data_question("LƯƠNG CỦA TÔI") is True
        assert is_personal_data_question("luong cua toi") is True

    def test_empty_and_whitespace_return_false(self):
        assert is_personal_data_question("") is False
        assert is_personal_data_question("   ") is False
```

- [ ] **Step 3.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_personal_data_detector.py -v
```

Expected: FAIL với `ModuleNotFoundError: No module named 'policybot.personal_data_detector'`.

- [ ] **Step 3.3: Implement module**

Create `policybot/personal_data_detector.py`:

```python
"""Detect questions about user's own personal data (BR-13).

When `is_personal_data_question(text)` returns True, the bot MUST skip
the LLM call and escalate directly. This is a pre-LLM hard gate.

Strategy: match when a personal-data KEYWORD co-occurs with a POSSESSIVE
marker (in either order, anywhere in the text).
"""
import re

POSSESSIVE = r"(của tôi|cua toi|tôi|toi)"
KEYWORDS = (
    r"(lương|luong|thu nhập|thu nhap|phụ cấp|phu cap|"
    r"phép|phep|nghỉ phép|nghi phep|"
    r"bhxh|bhyt|bảo hiểm|bao hiem|hợp đồng|hop dong)"
)

_PATTERN_KEYWORD_FIRST = re.compile(f"{KEYWORDS}.*{POSSESSIVE}", re.IGNORECASE)
_PATTERN_POSSESSIVE_FIRST = re.compile(f"{POSSESSIVE}.*{KEYWORDS}", re.IGNORECASE)


def is_personal_data_question(text: str) -> bool:
    """Return True if text matches a personal-data pattern (BR-13)."""
    if not text or not text.strip():
        return False
    normalized = text.strip()
    return bool(
        _PATTERN_KEYWORD_FIRST.search(normalized)
        or _PATTERN_POSSESSIVE_FIRST.search(normalized)
    )
```

- [ ] **Step 3.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_personal_data_detector.py -v
```

Expected: 6 tests PASS.

---

## Task 4: Port `conversation_log.py` (TDD)

**Files:**
- Create: `tests/test_conversation_log.py`
- Create: `policybot/conversation_log.py`

- [ ] **Step 4.1: Write failing tests**

Create `tests/test_conversation_log.py`:

```python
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
    with freeze_time("2026-05-11 10:00:00"):
        add_entry("test-conv", "user", "old")
    with freeze_time("2026-05-12 10:00:01"):
        sweep_expired()
    assert get_log("test-conv") == []


def test_sweep_keeps_recent_conversations():
    with freeze_time("2026-05-11 10:00:00"):
        add_entry("test-conv", "user", "recent")
    with freeze_time("2026-05-11 23:59:00"):
        sweep_expired()
    assert len(get_log("test-conv")) == 1
```

- [ ] **Step 4.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_conversation_log.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 4.3: Implement module**

Create `policybot/conversation_log.py`:

```python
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
```

- [ ] **Step 4.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_conversation_log.py -v
```

Expected: 6 tests PASS.

---

## Task 5: Port `audit_log.py` (TDD)

**Files:**
- Create: `tests/test_audit_log.py`
- Create: `policybot/audit_log.py`

- [ ] **Step 5.1: Write failing tests**

Create `tests/test_audit_log.py`:

```python
"""Tests for JSONL escalation audit log."""
import json
import os
from pathlib import Path
import pytest
from policybot.audit_log import write_escalation_log, EscalationLogEntry


TEST_LOG_DIR = Path.cwd() / ".tmp-test-logs"


@pytest.fixture(autouse=True)
def isolate_logs(monkeypatch):
    monkeypatch.setenv("AUDIT_LOG_DIR", str(TEST_LOG_DIR))
    if TEST_LOG_DIR.exists():
        for f in TEST_LOG_DIR.iterdir():
            f.unlink()
        TEST_LOG_DIR.rmdir()
    yield
    if TEST_LOG_DIR.exists():
        for f in TEST_LOG_DIR.iterdir():
            f.unlink()
        TEST_LOG_DIR.rmdir()


async def test_appends_entry_as_jsonl():
    entry: EscalationLogEntry = {
        "timestamp": "2026-05-11T10:00:00.000Z",
        "conversationId": "conv-1",
        "userName": "Nguyễn Văn A",
        "originalQuestion": "WFH dài hạn?",
        "clarifiedIntent": "chính sách WFH dài hạn",
        "finalAnswer": "Không tìm thấy...",
        "escalated": True,
        "ticketId": "ticket-123",
    }
    await write_escalation_log(entry)
    file = TEST_LOG_DIR / "2026-05-11.jsonl"
    content = file.read_text(encoding="utf-8")
    lines = content.strip().split("\n")
    assert len(lines) == 1
    assert json.loads(lines[0]) == entry


async def test_appends_multiple_entries_same_day():
    await write_escalation_log({
        "timestamp": "2026-05-11T10:00:00.000Z",
        "conversationId": "conv-1",
        "userName": "A",
        "originalQuestion": "q1",
        "clarifiedIntent": "i1",
        "finalAnswer": "a1",
        "escalated": True,
    })
    await write_escalation_log({
        "timestamp": "2026-05-11T11:00:00.000Z",
        "conversationId": "conv-2",
        "userName": "B",
        "originalQuestion": "q2",
        "clarifiedIntent": "i2",
        "finalAnswer": "a2",
        "escalated": False,
    })
    file = TEST_LOG_DIR / "2026-05-11.jsonl"
    lines = file.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 2
    assert json.loads(lines[0])["conversationId"] == "conv-1"
    assert json.loads(lines[1])["conversationId"] == "conv-2"


async def test_uses_utc_date_for_filename():
    await write_escalation_log({
        "timestamp": "2026-05-11T23:30:00.000Z",
        "conversationId": "conv-1",
        "userName": "A",
        "originalQuestion": "q",
        "clarifiedIntent": "i",
        "finalAnswer": "a",
        "escalated": False,
    })
    await write_escalation_log({
        "timestamp": "2026-05-12T00:30:00.000Z",
        "conversationId": "conv-2",
        "userName": "B",
        "originalQuestion": "q",
        "clarifiedIntent": "i",
        "finalAnswer": "a",
        "escalated": False,
    })
    files = sorted(p.name for p in TEST_LOG_DIR.iterdir())
    assert files == ["2026-05-11.jsonl", "2026-05-12.jsonl"]


async def test_creates_dir_if_missing():
    if TEST_LOG_DIR.exists():
        for f in TEST_LOG_DIR.iterdir():
            f.unlink()
        TEST_LOG_DIR.rmdir()
    await write_escalation_log({
        "timestamp": "2026-05-11T10:00:00.000Z",
        "conversationId": "conv-1",
        "userName": "A",
        "originalQuestion": "q",
        "clarifiedIntent": "i",
        "finalAnswer": "a",
        "escalated": False,
    })
    assert TEST_LOG_DIR.is_dir()
```

- [ ] **Step 5.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_audit_log.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 5.3: Implement module**

Create `policybot/audit_log.py`:

```python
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
```

- [ ] **Step 5.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_audit_log.py -v
```

Expected: 4 tests PASS.

---

## Task 6: Port `anthropic_client.py` (TDD)

**Files:**
- Create: `tests/test_anthropic_client.py`
- Create: `policybot/anthropic_client.py`

- [ ] **Step 6.1: Write failing tests**

Create `tests/test_anthropic_client.py`:

```python
"""Tests for system prompt loader (no live API calls)."""
import os
from pathlib import Path
import pytest
from policybot.anthropic_client import (
    load_system_prompt,
    _reset_system_prompt_cache,
)


@pytest.fixture(autouse=True)
def reset_cache():
    _reset_system_prompt_cache()
    yield
    _reset_system_prompt_cache()


def test_loads_prompt_from_env_path(tmp_path, monkeypatch):
    f = tmp_path / "test-prompt.md"
    f.write_text("test system prompt content", encoding="utf-8")
    monkeypatch.setenv("POLICY_BOT_SYSTEM_PROMPT_FILE", str(f))
    assert load_system_prompt() == "test system prompt content"


def test_returns_empty_when_file_missing(monkeypatch):
    monkeypatch.setenv("POLICY_BOT_SYSTEM_PROMPT_FILE", "/nonexistent/path.md")
    assert load_system_prompt() == ""


def test_caches_after_first_load(tmp_path, monkeypatch):
    f = tmp_path / "p.md"
    f.write_text("first", encoding="utf-8")
    monkeypatch.setenv("POLICY_BOT_SYSTEM_PROMPT_FILE", str(f))
    assert load_system_prompt() == "first"
    f.write_text("changed", encoding="utf-8")
    assert load_system_prompt() == "first"  # cached
    _reset_system_prompt_cache()
    assert load_system_prompt() == "changed"
```

- [ ] **Step 6.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_anthropic_client.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 6.3: Implement module**

Create `policybot/anthropic_client.py`:

```python
"""Anthropic LLM client wrapper for PolicyBot.

Sends conversation history to Claude via custom proxy
(ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN). System prompt loaded
once from prompts/policy-bot-system.md and cached.
"""
import os
from pathlib import Path
from typing import TypedDict

from anthropic import AsyncAnthropic, APIError


class ChatTurn(TypedDict):
    role: str  # "user" | "assistant"
    content: str


def _timeout_seconds() -> float:
    try:
        return max(1.0, int(os.getenv("ANTHROPIC_TIMEOUT_MS", "30000")) / 1000.0)
    except ValueError:
        return 30.0


def _max_tokens() -> int:
    try:
        v = int(os.getenv("LLM_MAX_TOKENS", "4096"))
        return v if v > 0 else 4096
    except ValueError:
        return 4096


def _model() -> str:
    return os.getenv("ANTHROPIC_DEFAULT_SONNET_MODEL") or "claude-sonnet-4-6"


def _prompt_file() -> Path:
    custom = os.getenv("POLICY_BOT_SYSTEM_PROMPT_FILE")
    if custom:
        return Path(custom)
    return Path(__file__).resolve().parent.parent / "prompts" / "policy-bot-system.md"


def _client() -> AsyncAnthropic:
    return AsyncAnthropic(
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
        auth_token=os.getenv("ANTHROPIC_AUTH_TOKEN") or None,
        api_key=os.getenv("ANTHROPIC_API_KEY") or "placeholder",
        timeout=_timeout_seconds(),
    )


# System prompt cache
_cached_system_prompt: str | None = None


def load_system_prompt() -> str:
    """Load and cache the system prompt. Returns '' if file missing."""
    global _cached_system_prompt
    if _cached_system_prompt is not None:
        return _cached_system_prompt
    try:
        _cached_system_prompt = _prompt_file().read_text(encoding="utf-8")
    except (FileNotFoundError, OSError) as e:
        print(f"[anthropic_client] Failed to load system prompt: {e}")
        _cached_system_prompt = ""
    return _cached_system_prompt


def _reset_system_prompt_cache() -> None:
    """Test helper — reset the cached prompt."""
    global _cached_system_prompt
    _cached_system_prompt = None


async def send_chat(
    history: list[ChatTurn],
    system_prompt: str | None = None,
) -> str:
    """Call Claude with conversation history. Returns reply text only.

    Raises RuntimeError on API errors (wraps anthropic.APIError).
    """
    if not history:
        raise ValueError("send_chat requires at least one message in history")

    system = system_prompt if system_prompt is not None else load_system_prompt()

    try:
        response = await _client().messages.create(
            model=_model(),
            max_tokens=_max_tokens(),
            system=system or None,
            messages=[{"role": t["role"], "content": t["content"]} for t in history],
        )
    except APIError as e:
        raise RuntimeError(f"LLM API error ({e.status_code}): {e.message}") from e

    parts: list[str] = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    reply = "".join(parts).strip()
    if not reply:
        raise RuntimeError("Empty response from LLM")
    return reply
```

- [ ] **Step 6.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_anthropic_client.py -v
```

Expected: 3 tests PASS.

---

## Task 7: Port `welcome_message.py` (no test needed — static string)

**Files:**
- Create: `policybot/welcome_message.py`

- [ ] **Step 7.1: Create module**

Create `policybot/welcome_message.py`:

```python
"""Welcome message shown when user is first added to bot chat (FR-13)."""

WELCOME_MESSAGE = "\n".join([
    "Xin chào! Tôi là **PolicyBot** — trợ lý tra cứu chính sách nội bộ NOIS.",
    "",
    "Bạn có thể hỏi tôi bất kỳ câu hỏi nào về policy, quy trình HR, hoặc guideline công ty.",
    "",
    "**Cách tôi hoạt động:**",
    "- Câu hỏi rõ ràng → tôi trả lời ngay",
    "- Câu hỏi mơ hồ → tôi sẽ hỏi lại để làm rõ",
    "- Câu vượt phạm vi tài liệu → tôi đề xuất gửi yêu cầu cho HR",
    "",
    "**Lệnh hỗ trợ:**",
    "- **/reset** — Bắt đầu cuộc trò chuyện mới",
    "- **/ticket** — Gửi yêu cầu hỗ trợ trực tiếp cho HR",
    "- **/direct <câu hỏi>** — Trả lời thẳng, không clarify",
    "",
    "**Lưu ý về dữ liệu:** Lịch sử hội thoại của bạn được lưu tạm 24h trong bộ nhớ bot, "
    "và được đưa vào ticket HR khi bạn xác nhận escalate. Gõ **/reset** để xoá lịch sử "
    "hội thoại hiện tại.",
])
```

- [ ] **Step 7.2: Verify import works**

```bash
cd C:/code/internal-chatbot-ms-team
uv run python -c "from policybot.welcome_message import WELCOME_MESSAGE; print(len(WELCOME_MESSAGE))"
```

Expected: prints a number > 500.

---

## Task 8: Port `ticket_service.py` (TDD)

**Files:**
- Create: `tests/test_ticket_service.py`
- Create: `policybot/ticket_service.py`

- [ ] **Step 8.1: Write failing tests**

Create `tests/test_ticket_service.py`:

```python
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
```

- [ ] **Step 8.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_ticket_service.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 8.3: Implement module**

Create `policybot/ticket_service.py`:

```python
"""Send HR ticket email via SMTP (Phase 1 escalation transport)."""
import html as html_module
import os
from datetime import datetime
from typing import TypedDict
from zoneinfo import ZoneInfo

from aiosmtplib import SMTP, SMTPException

from policybot.conversation_log import format_log_for_ticket


class TicketInfo(TypedDict, total=False):
    conversationId: str
    userName: str
    userQuestion: str
    botReply: str
    clarifiedIntent: str  # optional


def _escape(s: str) -> str:
    return html_module.escape(s, quote=True)


def build_ticket_html(ticket: TicketInfo, conversation_log: str | None = None) -> str:
    """Render HR ticket as HTML email body (pure function — testable)."""
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    now = datetime.now(tz).strftime("%d/%m/%Y, %H:%M:%S")

    intent_row = ""
    if ticket.get("clarifiedIntent"):
        intent_row = (
            f"<tr><td><b>Intent đã clarify</b></td>"
            f"<td>{_escape(ticket['clarifiedIntent'])}</td></tr>"
        )

    log_section = ""
    if conversation_log:
        log_section = (
            "<h3>Lịch sử trò chuyện đầy đủ</h3>"
            f'<pre style="background:#f5f5f5;padding:12px;border-radius:4px;'
            f'white-space:pre-wrap;">{_escape(conversation_log)}</pre>'
        )

    return (
        "<h2>PolicyBot — Yêu cầu hỗ trợ HR</h2>"
        '<table border="1" cellpadding="8" cellspacing="0" '
        'style="border-collapse:collapse;">'
        f"<tr><td><b>Thời gian</b></td><td>{_escape(now)}</td></tr>"
        f"<tr><td><b>Nhân viên</b></td><td>{_escape(ticket['userName'])}</td></tr>"
        f"<tr><td><b>Câu hỏi gốc</b></td><td>{_escape(ticket['userQuestion'])}</td></tr>"
        f"{intent_row}"
        f"<tr><td><b>Bot trả lời</b></td><td>{_escape(ticket['botReply'])}</td></tr>"
        "</table>"
        f"{log_section}"
        '<p style="color:#888;font-size:12px;">Email này được gửi tự động từ '
        "PolicyBot khi câu hỏi vượt phạm vi tài liệu.</p>"
    )


async def send_ticket_to_hr(ticket: TicketInfo) -> bool:
    """Send HR ticket via SMTP. Returns True on success."""
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")
    hr_email = os.getenv("HR_EMAIL", "")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    if not smtp_user or not hr_email:
        print("[Ticket] SMTP_USER hoặc HR_EMAIL chưa được cấu hình")
        return False

    log_text = format_log_for_ticket(ticket["conversationId"])
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    now = datetime.now(tz).strftime("%d/%m/%Y, %H:%M:%S")
    subject = f"[PolicyBot Ticket] Yêu cầu hỗ trợ từ {ticket['userName']} — {now}"
    html_body = build_ticket_html(ticket, log_text)

    message = (
        f"From: PolicyBot <{smtp_user}>\r\n"
        f"To: {hr_email}\r\n"
        f"Subject: {subject}\r\n"
        "MIME-Version: 1.0\r\n"
        "Content-Type: text/html; charset=utf-8\r\n\r\n"
        f"{html_body}"
    )

    try:
        async with SMTP(hostname=smtp_host, port=smtp_port, start_tls=True) as smtp:
            await smtp.login(smtp_user, smtp_pass)
            await smtp.sendmail(smtp_user, [hr_email], message.encode("utf-8"))
        print(f"[Ticket] Đã gửi ticket cho HR: {ticket['userName']}")
        return True
    except (SMTPException, OSError) as err:
        print(f"[Ticket] Lỗi gửi email: {err}")
        return False
```

- [ ] **Step 8.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_ticket_service.py -v
```

Expected: 5 tests PASS.

---

## Task 9: Port `bot.py` state machine (TDD)

**Files:**
- Create: `tests/test_bot.py`
- Create: `policybot/bot.py`

### Task 9A: Pure helpers (TDD)

- [ ] **Step 9A.1: Write tests for pure helpers**

Create `tests/test_bot.py`:

```python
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
```

- [ ] **Step 9A.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_bot.py -v
```

Expected: FAIL with `ModuleNotFoundError` or `ImportError`.

- [ ] **Step 9A.3: Implement bot.py with pure helpers + state machine**

Create `policybot/bot.py`:

```python
"""PolicyBot state machine + Bot Framework ActivityHandler.

LLM-driven smart triage: 1 LLM call/turn, parse [TAG] from response,
route to ANSWER/CLARIFY/CONFIRM/ESCALATE.
"""
import asyncio
import re
import time
from typing import Literal, TypedDict

from botbuilder.core import ActivityHandler, MessageFactory, TurnContext
from botbuilder.schema import ChannelAccount

from policybot.anthropic_client import send_chat
from policybot.audit_log import write_escalation_log
from policybot.conversation_log import (
    add_entry,
    clear_log,
    get_log,
    ChatRole,
)
from policybot.personal_data_detector import is_personal_data_question
from policybot.ticket_service import send_ticket_to_hr
from policybot.welcome_message import WELCOME_MESSAGE


# ===== Constants =====

YES_INPUTS = {"có", "co", "yes", "y", "ok", "đồng ý", "dong y"}
NO_INPUTS = {"không", "khong", "no", "n", "huỷ", "huy", "cancel"}
SKIP_INPUTS = {"bỏ qua", "bo qua", "skip", "pass"}

PENDING_ESCALATION_TTL_SECONDS = 5 * 60

LlmAction = Literal["ANSWER", "CLARIFY", "CONFIRM", "ESCALATE"]
ConfirmResult = Literal["yes", "no", "skip", "other"]


class ParsedLlmReply(TypedDict):
    action: LlmAction
    body: str


class ChatTurn(TypedDict):
    role: str
    content: str


class PendingEscalation(TypedDict):
    userQuestion: str
    botReply: str
    createdAt: float


# Per-conversation pending escalation state
_pending_escalation: dict[str, PendingEscalation] = {}

# Serialize message handling per conversation (avoid race conditions)
_conversation_locks: dict[str, asyncio.Lock] = {}


def _conv_lock(conversation_id: str) -> asyncio.Lock:
    lock = _conversation_locks.get(conversation_id)
    if lock is None:
        lock = asyncio.Lock()
        _conversation_locks[conversation_id] = lock
    return lock


# ===== Pure helpers =====

_TAG_PATTERN = re.compile(r"^\s*\[(ANSWER|CLARIFY|CONFIRM|ESCALATE)\]\s*", re.IGNORECASE)


def parse_llm_reply(raw: str) -> ParsedLlmReply:
    """Parse leading [TAG] from LLM response. Default to ANSWER if no tag."""
    m = _TAG_PATTERN.match(raw)
    if not m:
        return {"action": "ANSWER", "body": raw.strip()}
    return {
        "action": m.group(1).upper(),  # type: ignore[typeddict-item]
        "body": raw[m.end():].strip(),
    }


def normalize_confirm_input(text: str) -> ConfirmResult:
    """Map free-text user reply to yes/no/skip/other."""
    lower = text.strip().lower()
    if lower in YES_INPUTS:
        return "yes"
    if lower in NO_INPUTS:
        return "no"
    if lower in SKIP_INPUTS:
        return "skip"
    return "other"


def build_llm_history(entries: list[dict]) -> list[ChatTurn]:
    """Map conversation log entries to Anthropic chat format.

    Roles: user/confirm → "user", bot/clarify/answer → "assistant".
    """
    history: list[ChatTurn] = []
    for e in entries:
        role = e["role"]
        is_user_role = role in ("user", "confirm")
        history.append({
            "role": "user" if is_user_role else "assistant",
            "content": e["text"],
        })
    return history


# ===== Bot class =====


class PolicyBot(ActivityHandler):
    """Microsoft Teams bot — LLM-driven smart triage with HITL when needed."""

    async def on_members_added_activity(
        self,
        members_added: list[ChannelAccount],
        turn_context: TurnContext,
    ) -> None:
        for member in members_added:
            if member.id != turn_context.activity.recipient.id:
                await turn_context.send_activity(MessageFactory.text(WELCOME_MESSAGE))

    async def on_message_activity(self, turn_context: TurnContext) -> None:
        text = TurnContext.remove_recipient_mention(turn_context.activity) or ""
        if not text and turn_context.activity.text:
            text = turn_context.activity.text
        user_message = (text or "").strip()
        if not user_message:
            return

        conversation_id = turn_context.activity.conversation.id
        user_name = (
            turn_context.activity.from_property.name
            if turn_context.activity.from_property
            else "Unknown"
        )

        async with _conv_lock(conversation_id):
            await self._handle_message(
                conversation_id, user_name, user_message, turn_context
            )

    # ===== Internal handlers =====

    async def _handle_message(
        self,
        conversation_id: str,
        user_name: str,
        user_message: str,
        turn_context: TurnContext,
    ) -> None:
        lower = user_message.lower()

        # ===== Commands =====
        if lower == "/reset":
            clear_log(conversation_id)
            _pending_escalation.pop(conversation_id, None)
            await turn_context.send_activity(
                "Đã reset cuộc trò chuyện. Bạn có thể bắt đầu câu hỏi mới."
            )
            return

        if lower == "/ticket":
            await self._handle_ticket_command(conversation_id, user_name, turn_context)
            return

        if lower.startswith("/direct "):
            question = user_message[len("/direct "):].strip()
            if not question:
                await turn_context.send_activity("Cú pháp: `/direct <câu hỏi>`")
                return
            _pending_escalation.pop(conversation_id, None)
            add_entry(
                conversation_id,
                "user",
                f"{question}\n\n(Hệ thống: user dùng /direct, hãy trả lời thẳng — "
                "không [CLARIFY], không [CONFIRM])",
            )
            await self._call_llm_and_route(conversation_id, turn_context)
            return

        # ===== TTL drop for stale escalation =====
        stale = _pending_escalation.get(conversation_id)
        if stale and time.time() - stale["createdAt"] > PENDING_ESCALATION_TTL_SECONDS:
            _pending_escalation.pop(conversation_id, None)

        # ===== Active pending escalation =====
        active = _pending_escalation.get(conversation_id)
        if active:
            result = normalize_confirm_input(user_message)
            if result == "yes":
                _pending_escalation.pop(conversation_id, None)
                await self._create_ticket(
                    conversation_id,
                    user_name,
                    active["userQuestion"],
                    active["botReply"],
                    turn_context,
                )
                return
            if result in ("no", "skip"):
                _pending_escalation.pop(conversation_id, None)
                await turn_context.send_activity(
                    "OK, nếu cần hỗ trợ sau này, bạn có thể gõ **/ticket** "
                    "bất kỳ lúc nào."
                )
                return
            # Other: drop pending, treat as new message
            _pending_escalation.pop(conversation_id, None)

        # ===== Personal data hard-block (BR-13) =====
        if is_personal_data_question(user_message):
            add_entry(conversation_id, "user", user_message)
            await self._propose_escalation_direct(
                conversation_id,
                user_message,
                "Câu hỏi này liên quan đến dữ liệu cá nhân của bạn, tôi không có "
                "quyền truy cập. Bạn có muốn HR hỗ trợ trực tiếp không?",
                turn_context,
            )
            return

        # ===== Default: log + LLM + route =====
        add_entry(conversation_id, "user", user_message)
        await self._call_llm_and_route(conversation_id, turn_context)

    async def _call_llm_and_route(
        self,
        conversation_id: str,
        turn_context: TurnContext,
    ) -> None:
        # Show typing indicator
        await turn_context.send_activity({"type": "typing"})

        log = get_log(conversation_id)
        history = build_llm_history(log)

        try:
            reply = await send_chat(history)
        except Exception as e:
            print(f"[bot] LLM error: {e}")
            await turn_context.send_activity(
                "Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại sau."
            )
            return

        parsed = parse_llm_reply(reply)
        add_entry(conversation_id, "bot", reply)  # log raw with tag

        if parsed["action"] == "ESCALATE":
            await self._propose_escalation(conversation_id, parsed["body"], turn_context)
        else:
            # ANSWER / CLARIFY / CONFIRM all become user-visible messages
            await turn_context.send_activity(MessageFactory.text(parsed["body"]))

    async def _propose_escalation(
        self,
        conversation_id: str,
        reason_from_llm: str,
        turn_context: TurnContext,
    ) -> None:
        log = get_log(conversation_id)
        last_user = next(
            (e["text"] for e in reversed(log) if e["role"] == "user"),
            "(không có câu hỏi)",
        )
        _pending_escalation[conversation_id] = {
            "userQuestion": last_user,
            "botReply": reason_from_llm,
            "createdAt": time.time(),
        }
        prompt_text = (
            f"{reason_from_llm}\n\n---\n\n"
            "Bạn có muốn gửi yêu cầu cho HR để hỗ trợ trực tiếp không? "
            "(**Có** / **Không**)"
        )
        await turn_context.send_activity(MessageFactory.text(prompt_text))

    async def _propose_escalation_direct(
        self,
        conversation_id: str,
        user_question: str,
        prompt_text: str,
        turn_context: TurnContext,
    ) -> None:
        _pending_escalation[conversation_id] = {
            "userQuestion": user_question,
            "botReply": "(không gọi LLM — bị chặn bởi BR-13)",
            "createdAt": time.time(),
        }
        await turn_context.send_activity(
            MessageFactory.text(f"{prompt_text} (**Có** / **Không**)")
        )

    async def _handle_ticket_command(
        self,
        conversation_id: str,
        user_name: str,
        turn_context: TurnContext,
    ) -> None:
        pending = _pending_escalation.pop(conversation_id, None)
        if pending:
            await self._create_ticket(
                conversation_id,
                user_name,
                pending["userQuestion"],
                pending["botReply"],
                turn_context,
            )
            return

        log = get_log(conversation_id)
        last_user = next(
            (
                e
                for e in reversed(log)
                if e["role"] == "user" and e["text"].strip().lower() != "/ticket"
            ),
            None,
        )
        last_bot = next(
            (e for e in reversed(log) if e["role"] in ("bot", "answer")),
            None,
        )

        if last_user:
            await self._create_ticket(
                conversation_id,
                user_name,
                last_user["text"],
                last_bot["text"] if last_bot else "(Bot chưa trả lời)",
                turn_context,
            )
            return

        await turn_context.send_activity(
            "Bạn muốn gửi yêu cầu gì cho HR? Hãy nhập câu hỏi/mô tả vấn đề trước, "
            "sau đó gõ **/ticket** để gửi."
        )

    async def _create_ticket(
        self,
        conversation_id: str,
        user_name: str,
        user_question: str,
        bot_reply: str,
        turn_context: TurnContext,
    ) -> None:
        from datetime import datetime, timezone
        success = await send_ticket_to_hr({
            "conversationId": conversation_id,
            "userName": user_name,
            "userQuestion": user_question,
            "botReply": bot_reply,
        })
        try:
            await write_escalation_log({
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "conversationId": conversation_id,
                "userName": user_name,
                "originalQuestion": user_question,
                "clarifiedIntent": "",
                "finalAnswer": bot_reply,
                "escalated": success,
            })
        except Exception as e:
            print(f"[audit] write_escalation_log failed: {e}")

        await turn_context.send_activity(
            "Đã gửi yêu cầu cho HR. Bộ phận HR sẽ liên hệ bạn sớm nhất có thể."
            if success
            else "Không thể gửi yêu cầu lúc này. Vui lòng liên hệ HR trực tiếp."
        )
```

- [ ] **Step 9A.4: Run pure helper tests to verify pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_bot.py -v
```

Expected: 16 tests PASS (parse_llm_reply: 8, normalize_confirm_input: 4, build_llm_history: 4).

---

## Task 10: Implement `app.py` (aiohttp server)

**Files:**
- Create: `policybot/app.py`

- [ ] **Step 10.1: Create server entrypoint**

Create `policybot/app.py`:

```python
"""aiohttp server hosting PolicyBot — listens at /api/messages."""
import asyncio
import os
import sys
import traceback

from aiohttp import web
from botbuilder.core import (
    BotFrameworkAdapter,
    BotFrameworkAdapterSettings,
    TurnContext,
)
from botbuilder.schema import Activity
from dotenv import load_dotenv

from policybot.bot import PolicyBot
from policybot.conversation_log import sweep_expired

load_dotenv()


def _create_adapter() -> BotFrameworkAdapter:
    settings = BotFrameworkAdapterSettings(
        app_id=os.getenv("MICROSOFT_APP_ID", ""),
        app_password=os.getenv("MICROSOFT_APP_PASSWORD", ""),
        channel_auth_tenant=os.getenv("MICROSOFT_APP_TENANT_ID") or None,
    )
    adapter = BotFrameworkAdapter(settings)

    async def on_error(context: TurnContext, error: Exception):
        print(f"[on_turn_error] {error}", file=sys.stderr)
        traceback.print_exc()
        try:
            await context.send_activity("Đã xảy ra lỗi. Vui lòng thử lại sau.")
        except Exception:
            pass

    adapter.on_turn_error = on_error
    return adapter


ADAPTER = _create_adapter()
BOT = PolicyBot()


async def messages_handler(req: web.Request) -> web.Response:
    if "application/json" not in (req.headers.get("Content-Type") or ""):
        return web.Response(status=415)

    body = await req.json()
    activity = Activity().deserialize(body)
    auth_header = req.headers.get("Authorization", "")

    response = await ADAPTER.process_activity(activity, auth_header, BOT.on_turn)
    if response:
        return web.json_response(data=response.body, status=response.status)
    return web.Response(status=201)


async def health_handler(req: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def _sweeper_task():
    """Run conversation log sweep every hour."""
    while True:
        await asyncio.sleep(60 * 60)
        try:
            sweep_expired()
        except Exception as e:
            print(f"[sweeper] error: {e}")


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_post("/api/messages", messages_handler)
    app.router.add_get("/health", health_handler)

    async def start_bg(app: web.Application):
        app["sweeper"] = asyncio.create_task(_sweeper_task())

    async def stop_bg(app: web.Application):
        app["sweeper"].cancel()
        try:
            await app["sweeper"]
        except asyncio.CancelledError:
            pass

    app.on_startup.append(start_bg)
    app.on_cleanup.append(stop_bg)
    return app


def main():
    port = int(os.getenv("PORT", "3978"))
    print(f"PolicyBot đang chạy tại port {port}")
    web.run_app(create_app(), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
```

- [ ] **Step 10.2: Verify server starts without crashing**

Create a minimal `.env` từ `.env.example` (chỉ cần `PORT=3978`, các biến khác để trống cũng OK cho smoke test).

```bash
cd C:/code/internal-chatbot-ms-team
copy .env.example .env
uv run python -m policybot.app
```

Expected:
- Stdout in `PolicyBot đang chạy tại port 3978`
- Không crash trong 5 giây đầu
- Stop bằng Ctrl+C

Nếu OK → bỏ qua. Nếu fail → debug rồi quay lại.

---

## Task 11: Implement `cli.py` (local CLI tester)

**Files:**
- Create: `policybot/cli.py`

- [ ] **Step 11.1: Create CLI driver**

Create `policybot/cli.py`:

```python
"""Interactive CLI tester for PolicyBot — chat in terminal without Teams.

Usage: uv run python -m policybot.cli
"""
import asyncio
import sys
from typing import Any

from dotenv import load_dotenv

from policybot.bot import PolicyBot

load_dotenv()


class _MockTurnContext:
    """Minimal TurnContext stand-in for CLI use."""

    def __init__(self, conversation_id: str, user_name: str, text: str):
        self.activity = _MockActivity(conversation_id, user_name, text)

    async def send_activity(self, activity: Any) -> None:
        if isinstance(activity, dict):
            if activity.get("type") == "typing":
                return  # ignore typing indicators
            text = activity.get("text", "")
        elif isinstance(activity, str):
            text = activity
        else:
            text = getattr(activity, "text", str(activity))
        print(f"\n🤖 Bot: {text}\n")


class _MockActivity:
    def __init__(self, conversation_id: str, user_name: str, text: str):
        self.text = text
        self.type = "message"
        self.conversation = _MockConv(conversation_id)
        self.from_property = _MockFrom(user_name)
        self.recipient = _MockRecipient()


class _MockConv:
    def __init__(self, cid: str):
        self.id = cid


class _MockFrom:
    def __init__(self, name: str):
        self.id = "cli-user"
        self.name = name


class _MockRecipient:
    def __init__(self):
        self.id = "policybot"


async def chat_loop():
    bot = PolicyBot()
    conversation_id = "cli-conv-1"
    user_name = "CLI Tester"
    print("PolicyBot CLI — gõ tin nhắn, Ctrl+C để thoát.\n")

    while True:
        try:
            text = await asyncio.get_event_loop().run_in_executor(
                None, input, "👤 You: "
            )
        except (EOFError, KeyboardInterrupt):
            print("\nThoát.")
            return

        text = text.strip()
        if not text:
            continue

        ctx = _MockTurnContext(conversation_id, user_name, text)
        try:
            await bot.on_message_activity(ctx)  # type: ignore[arg-type]
        except Exception as e:
            print(f"\n❌ ERR: {e}\n", file=sys.stderr)


def main():
    asyncio.run(chat_loop())


if __name__ == "__main__":
    main()
```

- [ ] **Step 11.2: Smoke test CLI (requires Anthropic env vars)**

Trong `.env` đặt `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` valid, rồi:

```bash
cd C:/code/internal-chatbot-ms-team
uv run python -m policybot.cli
```

Type `Hi` rồi Enter. Expected: bot reply (đã strip tag) trong ~5-8 giây.

Nếu LLM fail 403/timeout → check env vars; nếu bot reply OK → migration thành công.

---

## Task 12: Full test run + verify clean

**Files:** None (verification only).

- [ ] **Step 12.1: Run full test suite**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest -v
```

Expected: tất cả tests PASS (~30+ tests across 6 test files).

- [ ] **Step 12.2: Verify coverage cho pure modules**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest --cov=policybot --cov-report=term-missing
```

Expected coverage ≥ 80% cho:
- `policybot/personal_data_detector.py`
- `policybot/conversation_log.py`
- `policybot/audit_log.py`
- `policybot/anthropic_client.py` (chỉ `load_system_prompt` được cover, `send_chat` mock)
- `policybot/ticket_service.py` (`build_ticket_html` cover, `send_ticket_to_hr` không cover ở unit level)
- `policybot/bot.py` (pure helpers cover, state machine bộ phận cover qua integration test sau)

- [ ] **Step 12.3: Verify no leftover TS-isms**

```bash
cd C:/code/internal-chatbot-ms-team
grep -r "AIQuinta\|threadId\|threadMap" policybot/ tests/
```

Expected: no matches. Nếu có → bóc nốt.

---

## Task 13: README

**Files:**
- Create: `README.md`

- [ ] **Step 13.1: Create README**

Create `README.md`:

```markdown
# PolicyBot (Python)

Internal Policy Chatbot for MS Teams — Python port of the TypeScript v0.3 implementation at `C:\code\teams-bot`.

LLM-driven smart triage: 1 Claude call per turn, the model decides via tag (`[ANSWER]`/`[CLARIFY]`/`[CONFIRM]`/`[ESCALATE]`) how to route each response.

## Quick start

```bash
# 1. Install deps
uv sync

# 2. Set up env
cp .env.example .env
# edit .env — set ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN, SMTP creds, etc.

# 3a. Run the bot server
uv run python -m policybot.app

# 3b. Or test interactively via CLI
uv run python -m policybot.cli

# 4. Run tests
uv run pytest -v
```

## Project layout

- `policybot/` — main package (one module per concern)
- `prompts/policy-bot-system.md` — Claude system prompt (defines tag behavior)
- `manifest/` — Teams app manifest for sideloading
- `tests/` — pytest unit tests
- `docs/superpowers/plans/` — implementation plans

## Env vars

See `.env.example`. Key ones:

| Var | Purpose |
|-----|---------|
| `MICROSOFT_APP_ID` / `MICROSOFT_APP_PASSWORD` | Bot Framework auth |
| `ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN` | LLM via proxy |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` / `HR_EMAIL` | HR ticket email |
| `AUDIT_LOG_DIR` | Where escalation JSONL files land (default `./logs/escalations`) |

## Architecture

See `docs/superpowers/plans/2026-05-11-port-bot-to-python.md` for the porting plan and `C:\code\teams-bot\docs\use-cases\UC-PB-01-policy-chatbot.md` v0.3 for the full use case spec.
```

---

## Self-Review Checklist

**1. Spec coverage** (cross-reference với code TS hiện tại):

| TS feature | Python task | Note |
| --- | --- | --- |
| `aiqClient.sendChat` / `loadSystemPrompt` | Task 6 | ✓ |
| `bot.parseLlmReply` / `normalizeConfirmInput` / `buildLlmHistory` | Task 9A | ✓ |
| `bot` state machine (commands, pending escalation, BR-13 gate) | Task 9 | ✓ |
| `conversationLog` (5 roles, TTL, cap, format) | Task 4 | ✓ |
| `personalDataDetector` (bidirectional regex) | Task 3 | ✓ |
| `auditLog` (JSONL, daily rotation) | Task 5 | ✓ |
| `ticketService` (HTML render, SMTP send) | Task 8 | ✓ |
| `welcomeMessage` | Task 7 | ✓ |
| `index.ts` (restify) → aiohttp server | Task 10 | ✓ |
| `cli.ts` | Task 11 | ✓ |
| `prompts/` + `manifest/` | Task 2 | ✓ |
| Tests cho 6 modules | Each task | ✓ |
| `_reset_system_prompt_cache` test helper | Task 6 | ✓ |
| Sweep TTL background task | Task 10 | ✓ (aiohttp background) |
| Per-conversation lock | Task 9 | ✓ (asyncio.Lock) |

Không phát hiện feature gap.

**2. Placeholder scan:** Đã kiểm tra — không có "TODO/TBD/implement later/fill in details". Mỗi step có code block hoặc command cụ thể.

**3. Type consistency:**
- `ChatTurn` (TypedDict) consistent giữa `anthropic_client.py` và `bot.py` ✓
- `ChatRole` Literal type khớp với log entry roles ✓
- `LlmAction` Literal khớp với regex group capture ✓
- `PendingEscalation` TypedDict fields khớp với usage trong bot.py ✓
- Function names: `parse_llm_reply` (consistent), `normalize_confirm_input` (consistent), `build_llm_history` (consistent) ✓

Không inconsistency.

---

## Plan Summary

- **13 tasks**, ~45 steps tổng
- **TDD throughout** cho 5 module có logic (3, 4, 5, 6, 8, 9A); welcome/cli/app chỉ smoke test
- **No commit steps** — git workflow handled separately
- **Estimated execution time**: ~6-10 giờ focused work (1 ngày)
- **Out of scope**: PDF document search → plan riêng sau khi convert done + smoke test pass
- **Reference TS source**: `C:\code\teams-bot\src\` — đối chiếu khi confusion về behavior

## Execution Handoff

Plan complete and saved to `C:\code\internal-chatbot-ms-team\docs\superpowers\plans\2026-05-11-port-bot-to-python.md`. Two execution options:

**1. Subagent-Driven (recommended)** — fresh subagent per task + review giữa các task, lặp nhanh
**2. Inline Execution** — chạy tasks trong session này, checkpoints giữa các task để review

Which approach?
