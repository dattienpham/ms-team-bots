"""Interactive CLI cho RecruitBot — chat trên terminal không cần Teams.

Usage:
    .venv\\Scripts\\python.exe -m agents.recruitbot.cli

Lệnh đặc biệt trong CLI:
    /upload <đường dẫn file>   — upload CV (PDF, docx, txt)
    /reset                     — xoá lịch sử hội thoại
    /addjob <id> <tên>
    <nội dung JD>              — thêm job (gõ Enter sau tên, rồi paste JD, Enter 2 lần để gửi)
    Ctrl+C hoặc /quit          — thoát
"""
import asyncio
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

import agents.recruitbot.bot as _bot_module
from agents.recruitbot.bot import RecruitBot, set_file_downloader


# ── Mock file downloader ──────────────────────────────────────────────────

_pending_upload: dict[str, bytes] = {}  # url → bytes


async def _local_downloader(url: str, _ctx: Any) -> bytes:
    return _pending_upload.get(url, b"")


set_file_downloader(_local_downloader)


# ── Mock infra ────────────────────────────────────────────────────────────

class _MockAttachment:
    def __init__(self, name: str, url: str):
        self.name = name
        self.content = {"downloadUrl": url}
        self.content_url = None


class _MockActivity:
    def __init__(self, conv_id: str, text: str,
                 attachments: list | None = None):
        self.id = "cli-msg"
        self.text = text
        self.type = "message"
        self.timestamp = None
        self.conversation = type("C", (), {
            "id": conv_id, "is_group": False, "name": "", "conversation_type": ""
        })()
        self.from_property = type("F", (), {
            "id": "cli-user", "name": "You", "role": "user", "aad_object_id": None
        })()
        self.recipient = type("R", (), {
            "id": "recruitbot", "name": "RecruitBot", "role": "bot", "aad_object_id": None
        })()
        self.entities = []
        self.channel_id = "cli"
        self.service_url = "https://cli.local"
        self.locale = "vi-VN"
        self.attachments = attachments or []


class _MockTurnContext:
    def __init__(self, conv_id: str, text: str,
                 attachments: list | None = None):
        self.activity = _MockActivity(conv_id, text, attachments)
        self.adapter = None

    async def send_activity(self, activity: Any) -> None:
        if isinstance(activity, dict):
            if activity.get("type") == "typing":
                print("Bot: ...", flush=True)
                return
            text = activity.get("text", "")
        elif isinstance(activity, str):
            text = activity
        else:
            text = getattr(activity, "text", str(activity))
        if text:
            print(f"\nBot: {text}\n")

    @staticmethod
    def remove_recipient_mention(activity: Any) -> str:
        return activity.text or ""

    @staticmethod
    def get_conversation_reference(activity: Any) -> dict:
        return {"conversation_id": activity.conversation.id}


# ── Input helpers ─────────────────────────────────────────────────────────

def _read_line(prompt: str) -> str:
    """Blocking stdin read, run in executor."""
    return input(prompt)


async def _get_input(prompt: str) -> str:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _read_line, prompt)


async def _get_multiline(first_line: str) -> str:
    """Collect multi-line input until user enters a blank line."""
    lines = [first_line]
    print("  (tiếp tục nhập, Enter 2 lần để gửi)")
    while True:
        line = await _get_input("")
        if line == "":
            break
        lines.append(line)
    return "\n".join(lines)


# ── Main chat loop ─────────────────────────────────────────────────────────

HELP_TEXT = """\
RecruitBot CLI — lệnh có sẵn:
  /upload <path>   — upload file CV (PDF, docx, txt)
  /post [N] <JD>   — soạn N bài đăng LinkedIn
  /addjob <id> <tên vị trí>
  <nội dung JD>    — thêm vị trí tuyển dụng (Enter 2 lần để gửi)
  /jobs            — xem danh sách vị trí
  /reset           — xoá lịch sử
  /quit hoặc Ctrl+C — thoát
"""


async def chat_loop():
    bot = RecruitBot()
    conv_id = "cli-conv-1"
    print(HELP_TEXT)

    while True:
        try:
            raw = await _get_input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nThoát.")
            return

        text = raw.strip()
        if not text:
            continue

        if text.lower() in ("/quit", "/exit"):
            print("Thoát.")
            return

        attachments: list[_MockAttachment] = []

        # /upload <path> — đọc file từ disk, tạo attachment giả
        if text.lower().startswith("/upload"):
            parts = text.split(maxsplit=1)
            if len(parts) < 2 or not parts[1].strip():
                print("Bot: Dùng: /upload <đường dẫn file>\n")
                continue
            file_path = Path(parts[1].strip().strip('"'))
            if not file_path.exists():
                print(f"Bot: Không tìm thấy file: {file_path}\n")
                continue
            file_bytes = file_path.read_bytes()
            url = f"mock://{file_path.name}"
            _pending_upload[url] = file_bytes
            attachments.append(_MockAttachment(file_path.name, url))
            text = ""  # gửi attachment không có text đi kèm

        # /addjob cần multi-line (ID + tên trên dòng 1, JD từ dòng 2 trở đi)
        elif text.lower().startswith("/addjob"):
            # Nếu chưa có newline (user chỉ gõ dòng đầu), collect thêm
            if "\n" not in text:
                text = await _get_multiline(text)

        ctx = _MockTurnContext(conv_id, text, attachments if attachments else None)
        try:
            await bot.on_message_activity(ctx)  # type: ignore[arg-type]
        except Exception as e:
            print(f"\nERR: {e}\n", file=sys.stderr)


def main():
    asyncio.run(chat_loop())


if __name__ == "__main__":
    main()
