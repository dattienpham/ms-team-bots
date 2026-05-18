"""CLI test runner cho RecruitBot — chạy end-to-end không cần Teams.

LLM thật được dùng cho /post và CV screening.
File download được mock để inject CV bytes từ terminal.

Usage:
    .venv\\Scripts\\python.exe -m tests.cli_test_runner_recruit
    .venv\\Scripts\\python.exe -m tests.cli_test_runner_recruit --filter cv
    .venv\\Scripts\\python.exe -m tests.cli_test_runner_recruit --case TC-05
"""
import asyncio
import sys
import argparse
from dataclasses import dataclass, field
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv
load_dotenv()

# ── Reset module state trước khi import bot ────────────────────────────────
from agents.recruitbot import job_store as _js
_js.clear_all()

import agents.recruitbot.bot as _bot_module
from agents.recruitbot.bot import RecruitBot, set_file_downloader


# ===== Mock file downloader =====

# {url: bytes} — populated per test case
_fake_files: dict[str, bytes] = {}


async def _mock_downloader(url: str, _ctx: Any) -> bytes:
    return _fake_files.get(url, b"fake content")


set_file_downloader(_mock_downloader)


# ===== Mock TurnContext =====

class _MockAttachment:
    def __init__(self, name: str, url: str):
        self.name = name
        self.content = {"downloadUrl": url}
        self.content_url = None


class _MockActivity:
    def __init__(self, conv_id: str, user: str, text: str,
                 attachments: list | None = None):
        self.id = f"msg-{conv_id}"
        self.text = text
        self.type = "message"
        self.timestamp = None
        self.conversation = type("C", (), {"id": conv_id, "is_group": False,
                                           "name": "", "conversation_type": ""})()
        self.from_property = type("F", (), {"id": "tester", "name": user,
                                            "role": "user", "aad_object_id": None})()
        self.recipient = type("R", (), {"id": "recruitbot", "name": "RecruitBot",
                                        "role": "bot", "aad_object_id": None})()
        self.entities = []
        self.channel_id = "cli"
        self.service_url = "https://cli.local"
        self.attachments = attachments or []
        self.locale = "vi-VN"


class _MockTurnContext:
    def __init__(self, conv_id: str, user: str, text: str,
                 attachments: list | None = None):
        self.activity = _MockActivity(conv_id, user, text, attachments)
        self._replies: list[str] = []
        self.adapter = None

    async def send_activity(self, activity: Any) -> None:
        if isinstance(activity, dict):
            if activity.get("type") == "typing":
                return
            text = activity.get("text", "")
        elif isinstance(activity, str):
            text = activity
        else:
            text = getattr(activity, "text", str(activity))
        if text:
            self._replies.append(text)

    @staticmethod
    def remove_recipient_mention(activity: Any) -> str:
        return activity.text or ""

    @staticmethod
    def get_conversation_reference(activity: Any) -> dict:
        return {"conversation_id": activity.conversation.id}


# ===== CV mẫu =====

_SAMPLE_CV = """HỌ TÊN: Nguyễn Văn Test
EMAIL: test@example.com
ĐIỆN THOẠI: 0901234567

KINH NGHIỆM (5 năm):
- Senior Python Developer tại TechCo (2021–nay)
  • Phát triển backend với FastAPI, PostgreSQL, Redis
  • Deploy trên AWS (EC2, S3, RDS), CI/CD với GitHub Actions
  • Tăng hiệu suất API 40% qua caching và query optimization
- Backend Developer tại StartupXYZ (2019–2021)
  • Xây dựng REST API với Django, MySQL
  • Tích hợp payment gateway (VNPay, MoMo)

HỌC VẤN:
Kỹ sư CNTT — Đại học Bách Khoa TP.HCM (2015–2019)

KỸ NĂNG: Python, FastAPI, Django, PostgreSQL, Redis, AWS, Docker, Git

NGOẠI NGỮ: TOEIC 750

GIỚI THIỆU:
Tôi có 5 năm kinh nghiệm backend, đam mê xây dựng hệ thống scalable và clean code.
Đã dẫn dắt team 3 người, có kinh nghiệm mentor junior dev.
"""

_SAMPLE_JD = """Vị trí: Senior Backend Engineer
Yêu cầu:
- Tối thiểu 4 năm kinh nghiệm Python backend
- Thành thạo FastAPI hoặc Django
- Có kinh nghiệm với PostgreSQL, Redis
- Kinh nghiệm cloud (AWS hoặc GCP)
- Tiếng Anh giao tiếp được
Mức lương: 20–35 triệu gross
"""


# ===== Test case definition =====

@dataclass
class Turn:
    input: str
    expect_contains: list[str] = field(default_factory=list)
    expect_not_contains: list[str] = field(default_factory=list)
    attachment_name: str = ""   # tên file đính kèm (nếu có)
    attachment_bytes: bytes = b""
    note: str = ""


@dataclass
class TestCase:
    id: str
    name: str
    category: str
    turns: list[Turn]
    setup: list[str] = field(default_factory=list)  # lệnh chạy trước (không check)


# ===== Bộ test cases =====

TEST_CASES: list[TestCase] = [

    # ── JOBS CRUD ──────────────────────────────────────────────────────────

    TestCase(
        id="TC-01",
        name="/jobs khi chưa có vị trí → thông báo trống",
        category="jobs",
        turns=[
            Turn(
                input="/jobs",
                expect_contains=["Chưa có", "addjob"],
                note="Store trống, bot hướng dẫn thêm job",
            ),
        ],
    ),

    TestCase(
        id="TC-02",
        name="/addjob → xác nhận lưu",
        category="jobs",
        turns=[
            Turn(
                input=f"/addjob BE-001 Senior Backend Engineer\n{_SAMPLE_JD}",
                expect_contains=["Đã lưu", "BE-001"],
                note="Bot xác nhận đã lưu JD",
            ),
        ],
    ),

    TestCase(
        id="TC-03",
        name="/addjob rồi /jobs → hiện danh sách",
        category="jobs",
        setup=[f"/addjob FE-001 Frontend Engineer\nYêu cầu: React, TypeScript"],
        turns=[
            Turn(
                input="/jobs",
                expect_contains=["FE-001", "Frontend"],
                note="Sau khi thêm, /jobs phải hiện đúng vị trí",
            ),
        ],
    ),

    # ── /post command ───────────────────────────────────────────────────────

    TestCase(
        id="TC-04",
        name="/post không có JD → hướng dẫn",
        category="post",
        turns=[
            Turn(
                input="/post",
                expect_contains=["JD", "paste", "/post"],
                note="Không có nội dung → bot nhắc paste JD",
            ),
        ],
    ),

    TestCase(
        id="TC-05",
        name="/post 1 với JD inline → trả về bài đăng + lịch (LLM)",
        category="post",
        turns=[
            Turn(
                input=f"/post 1 {_SAMPLE_JD}",
                expect_contains=["bài đăng", "Lịch đăng"],
                note="LLM tạo bài + lịch. Cần ANTHROPIC_AUTH_TOKEN để pass.",
            ),
        ],
    ),

    TestCase(
        id="TC-06",
        name="/post 2 với JD inline → 2 bài đăng (LLM)",
        category="post",
        turns=[
            Turn(
                input=f"/post 2 {_SAMPLE_JD}",
                expect_contains=["Đã soạn **2**", "Bài 1", "Bài 2"],
                note="Count=2, output phải có cả Bài 1 và Bài 2",
            ),
        ],
    ),

    # ── CV screening ────────────────────────────────────────────────────────

    TestCase(
        id="TC-07",
        name="Upload CV khi chưa có job → nhắc thêm job trước",
        category="cv",
        turns=[
            Turn(
                input="",
                attachment_name="cv_test.txt",
                attachment_bytes=_SAMPLE_CV.encode("utf-8"),
                expect_contains=["Chưa có vị trí", "addjob"],
                note="Không có job nào → bot hướng dẫn thêm job trước",
            ),
        ],
    ),

    TestCase(
        id="TC-08",
        name="Upload CV → bot hỏi job ID → nhập job không tồn tại → lỗi rõ ràng",
        category="cv",
        setup=[f"/addjob BE-002 Backend Engineer\n{_SAMPLE_JD}"],
        turns=[
            Turn(
                input="",
                attachment_name="cv_test.txt",
                attachment_bytes=_SAMPLE_CV.encode("utf-8"),
                expect_contains=["BE-002", "job ID"],
                note="Turn 1: bot hỏi chọn job",
            ),
            Turn(
                input="NONEXISTENT-999",
                expect_contains=["Không tìm thấy", "jobs"],
                note="Turn 2: job không tồn tại → thông báo lỗi",
            ),
        ],
    ),

    TestCase(
        id="TC-09",
        name="Upload CV → chọn job → nhận kết quả sàng lọc đầy đủ (LLM)",
        category="cv-llm",
        setup=[f"/addjob BE-003 Senior Backend Engineer\n{_SAMPLE_JD}"],
        turns=[
            Turn(
                input="",
                attachment_name="cv_nguyen_van_test.txt",
                attachment_bytes=_SAMPLE_CV.encode("utf-8"),
                expect_contains=["BE-003", "job ID"],
                note="Turn 1: bot nhận CV, hỏi job",
            ),
            Turn(
                input="BE-003",
                expect_contains=["Kết quả sàng lọc", "Điểm tổng", "Chi tiết điểm",
                                  "Draft email"],
                note="Turn 2: LLM chấm điểm. YÊU CẦU: ANTHROPIC_AUTH_TOKEN hợp lệ.",
            ),
        ],
    ),

    # ── /reset ──────────────────────────────────────────────────────────────

    TestCase(
        id="TC-10",
        name="/reset → xoá pending CV và log",
        category="commands",
        setup=[f"/addjob BE-004 Backend\n{_SAMPLE_JD}"],
        turns=[
            Turn(
                input="",
                attachment_name="cv.txt",
                attachment_bytes=b"CV content",
                expect_contains=["BE-004"],
                note="Turn 1: upload CV → bot hỏi job (CV vào pending state)",
            ),
            Turn(
                input="/reset",
                expect_contains=["reset", "câu hỏi mới"],
                note="Turn 2: reset xoá pending state",
            ),
            Turn(
                input="/jobs",
                expect_contains=["BE-004", "Backend"],
                expect_not_contains=["Kết quả sàng lọc"],
                note="Turn 3: pending đã bị xoá → /jobs hoạt động bình thường",
            ),
        ],
    ),
]


# ===== Runner =====

RESET = "\033[0m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
DIM = "\033[2m"


def _check(reply: str, turn: Turn) -> tuple[bool, list[str]]:
    reasons = []
    if not turn.expect_contains and not turn.expect_not_contains:
        return True, []
    lower = reply.lower()
    matched_any = any(kw.lower() in lower for kw in turn.expect_contains)
    if turn.expect_contains and not matched_any:
        reasons.append(f"Thiếu một trong: {turn.expect_contains}")
    for kw in turn.expect_not_contains:
        if kw.lower() in lower:
            reasons.append(f"Có chứa từ không mong muốn: '{kw}'")
    return len(reasons) == 0, reasons


def _make_ctx(conv_id: str, turn: Turn) -> _MockTurnContext:
    attachments = []
    if turn.attachment_name and turn.attachment_bytes:
        url = f"mock://{turn.attachment_name}"
        _fake_files[url] = turn.attachment_bytes
        attachments.append(_MockAttachment(turn.attachment_name, url))
    return _MockTurnContext(conv_id, "Tester", turn.input, attachments)


async def _run_setup(bot: RecruitBot, conv_id: str, commands: list[str]) -> None:
    for cmd in commands:
        ctx = _MockTurnContext(conv_id + "-setup", "Setup", cmd)
        await bot.on_message_activity(ctx)  # type: ignore[arg-type]


async def run_test(bot: RecruitBot, tc: TestCase, verbose: bool = True) -> bool:
    conv_id = f"test-{tc.id}"
    passed = True

    # Reset state cho mỗi TC
    from shared.conversation_log import clear_log
    clear_log(conv_id)
    clear_log(conv_id + "-setup")
    _bot_module._pending_cv.pop(conv_id, None)
    _bot_module._hr_conv_refs.pop(conv_id, None)
    _js.clear_all()

    if verbose:
        print(f"\n{BOLD}{CYAN}[{tc.id}]{RESET} {tc.name} ({tc.category})")

    if tc.setup:
        await _run_setup(bot, conv_id, tc.setup)

    for i, turn in enumerate(tc.turns, 1):
        ctx = _make_ctx(conv_id, turn)

        # Gửi turn — attachment-only turn có text rỗng
        if turn.attachment_name or turn.input.strip():
            await bot.on_message_activity(ctx)  # type: ignore[arg-type]

        reply = " ".join(ctx._replies).strip()

        if not turn.input.strip() and not turn.attachment_name and not turn.expect_contains:
            if verbose:
                print(f"  Turn {i}: {DIM}(skipped){RESET} {GREEN}OK{RESET}")
            continue

        ok, reasons = _check(reply, turn)
        if not ok:
            passed = False

        if verbose:
            status = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
            label = turn.attachment_name or turn.input[:60]
            print(f"  Turn {i}: {DIM}> {label}{RESET}")
            print(f"          {DIM}< {reply[:140].replace(chr(10), ' ')}{RESET}")
            if turn.note:
                print(f"          {DIM}# {turn.note}{RESET}")
            print(f"          {status}")
            if not ok:
                for r in reasons:
                    print(f"          {RED}  ✗ {r}{RESET}")

    return passed


async def main(filter_str: str | None = None, case_id: str | None = None):
    bot = RecruitBot()

    cases = TEST_CASES
    if case_id:
        cases = [tc for tc in cases if tc.id.upper() == case_id.upper()]
    elif filter_str:
        cases = [
            tc for tc in cases
            if filter_str.lower() in tc.name.lower()
            or filter_str.lower() in tc.category.lower()
            or filter_str.lower() in tc.id.lower()
        ]

    if not cases:
        print(f"{YELLOW}Không tìm thấy test case nào khớp.{RESET}")
        return

    total = len(cases)
    passed_count = 0
    failed_ids: list[str] = []

    print(f"\n{BOLD}RecruitBot CLI Test Runner — {total} test case(s){RESET}")
    print("=" * 60)

    for tc in cases:
        ok = await run_test(bot, tc, verbose=True)
        if ok:
            passed_count += 1
        else:
            failed_ids.append(tc.id)

    print("\n" + "=" * 60)
    print(f"{BOLD}Kết quả: {passed_count}/{total} passed{RESET}")
    if failed_ids:
        print(f"{RED}Failed: {', '.join(failed_ids)}{RESET}")
        sys.exit(1)
    else:
        print(f"{GREEN}Tất cả passed!{RESET}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RecruitBot CLI test runner")
    parser.add_argument("--filter", help="Lọc theo tên / category / ID (vd: cv, post, jobs)")
    parser.add_argument("--case", help="Chạy đúng 1 test case (vd: TC-05)")
    args = parser.parse_args()
    asyncio.run(main(filter_str=args.filter, case_id=args.case))
