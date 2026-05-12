"""Manual CLI test runner — chạy bộ test cases tự động qua PolicyBot CLI.

Usage:
    uv run python -m tests.cli_test_runner
    uv run python -m tests.cli_test_runner --filter chung_chi
    uv run python -m tests.cli_test_runner --case TC-01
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

from policybot.bot import PolicyBot


# ===== Mock infra (reuse pattern từ cli.py) =====

class _MockActivity:
    def __init__(self, conv_id: str, user: str, text: str):
        self.text = text
        self.type = "message"
        self.conversation = type("C", (), {"id": conv_id})()
        self.from_property = type("F", (), {"id": "test-user", "name": user})()
        self.recipient = type("R", (), {"id": "policybot"})()
        self.entities = []
        self.channel_id = "cli"
        self.service_url = ""


class _MockTurnContext:
    def __init__(self, conv_id: str, user: str, text: str):
        self.activity = _MockActivity(conv_id, user, text)
        self._replies: list[str] = []

    async def send_activity(self, activity: Any) -> None:
        if isinstance(activity, dict):
            if activity.get("type") == "typing":
                return
            text = activity.get("text", "")
        elif isinstance(activity, str):
            text = activity
        else:
            text = getattr(activity, "text", str(activity))
        self._replies.append(text)


# ===== Test case definition =====

@dataclass
class Turn:
    """Một lượt trong conversation."""
    input: str
    expect_contains: list[str] = field(default_factory=list)   # bot reply phải chứa ít nhất 1 trong các string này
    expect_not_contains: list[str] = field(default_factory=list)  # bot reply KHÔNG được chứa
    note: str = ""


@dataclass
class TestCase:
    id: str
    name: str
    category: str
    turns: list[Turn]
    reset_before: bool = True  # mỗi TC mặc định dùng conversation riêng


# ===== Bộ test cases =====

TEST_CASES: list[TestCase] = [

    # ── HAPPY PATH — ANSWER trực tiếp ──────────────────────────────────────

    TestCase(
        id="TC-01",
        name="Câu chào → ANSWER ngay",
        category="answer",
        turns=[
            Turn(
                input="Hi",
                expect_contains=["PolicyBot", "chào", "hỗ trợ"],
                note="Bot phải chào lại và giới thiệu bản thân",
            )
        ],
    ),

    TestCase(
        id="TC-02",
        name="Hỏi chính sách nghỉ phép → ANSWER có nội dung",
        category="answer",
        turns=[
            Turn(
                input="1 năm được nghỉ phép mấy ngày?",
                expect_contains=["ngày", "phép", "năm"],
                expect_not_contains=["HR để được hỗ trợ"],
                note="Câu factual rõ ràng, bot phải trả lời thẳng không ESCALATE",
            )
        ],
    ),

    TestCase(
        id="TC-03",
        name="Hỏi chính sách thi chứng chỉ → ANSWER có nội dung",
        category="answer",
        turns=[
            Turn(
                input="chính sách thi chứng chỉ của công ty là gì",
                expect_contains=["chứng chỉ", "hỗ trợ"],
                expect_not_contains=["không tìm thấy thông tin"],
                note="Core test case — RAG phải retrieve được BUSINESSTRIP chunks",
            )
        ],
    ),

    TestCase(
        id="TC-04",
        name="Hỏi phí công tác → ANSWER",
        category="answer",
        turns=[
            Turn(
                input="Công ty hỗ trợ chi phí công tác như thế nào?",
                expect_contains=["công tác", "hỗ trợ"],
                note="Nội dung có trong BUSINESSTRIP PDF",
            )
        ],
    ),

    # ── CLARIFY ────────────────────────────────────────────────────────────

    TestCase(
        id="TC-05",
        name="Câu mơ hồ → CLARIFY",
        category="clarify",
        turns=[
            Turn(
                input="Bảo hiểm?",
                expect_contains=["BHYT", "BHXH"],
                note="Quá ngắn, LLM phải hỏi lại loại bảo hiểm",
            )
        ],
    ),

    TestCase(
        id="TC-06",
        name="Clarify multi-turn → ANSWER",
        category="clarify",
        turns=[
            Turn(
                input="Nghỉ?",
                expect_contains=["nghỉ", "?"],
                note="Turn 1: bot clarify loại nghỉ",
            ),
            Turn(
                input="Nghỉ phép năm",
                expect_contains=["ngày", "phép"],
                note="Turn 2: user clarify → bot trả lời",
            ),
        ],
    ),

    # ── ESCALATE ───────────────────────────────────────────────────────────

    TestCase(
        id="TC-07",
        name="Câu vượt phạm vi → ESCALATE + prompt Có/Không",
        category="escalate",
        turns=[
            Turn(
                input="Chính sách work-from-home dài hạn từ tỉnh khác là gì?",
                expect_contains=["HR", "Có", "Không"],
                note="WFH không có trong tài liệu → ESCALATE",
            )
        ],
    ),

    TestCase(
        id="TC-08",
        name="Escalate → user trả Có → xác nhận gửi ticket",
        category="escalate",
        turns=[
            Turn(
                input="Tôi muốn hỏi về chính sách cổ phần nhân viên",
                expect_contains=["HR", "Có"],
                note="Turn 1: ESCALATE",
            ),
            Turn(
                input="Có",
                expect_contains=["HR", "yêu cầu"],
                note="Turn 2: confirm → bot gửi ticket (hoặc báo lỗi SMTP graceful)",
            ),
        ],
    ),

    TestCase(
        id="TC-09",
        name="Escalate → user trả Không → huỷ",
        category="escalate",
        turns=[
            Turn(
                input="Hỏi về lương thưởng cuối năm tính thế nào?",
                expect_contains=["HR", "Có"],
                note="Turn 1: ESCALATE",
            ),
            Turn(
                input="Không",
                expect_contains=["ticket", "lúc nào"],
                note="Turn 2: user từ chối → bot huỷ pending",
            ),
        ],
    ),

    # ── BR-13 — Personal data hard-block ──────────────────────────────────

    TestCase(
        id="TC-10",
        name="Hỏi dữ liệu cá nhân → bypass LLM, ESCALATE ngay",
        category="personal_data",
        turns=[
            Turn(
                input="Tôi còn bao nhiêu ngày phép?",
                expect_contains=["cá nhân", "HR", "Có"],
                expect_not_contains=["Document"],
                note="BR-13: bot không gọi LLM, ESCALATE ngay",
            )
        ],
    ),

    TestCase(
        id="TC-11",
        name="Hỏi lương cá nhân → ESCALATE",
        category="personal_data",
        turns=[
            Turn(
                input="Lương tháng này của tôi là bao nhiêu?",
                expect_contains=["cá nhân", "HR"],
                note="BR-13 phải detect 'lương.*của tôi'",
            )
        ],
    ),

    # ── COMMANDS ───────────────────────────────────────────────────────────

    TestCase(
        id="TC-12",
        name="/reset → xoá conversation",
        category="commands",
        turns=[
            Turn(input="Nghỉ phép mấy ngày?", expect_contains=["ngày"]),
            Turn(
                input="/reset",
                expect_contains=["reset", "câu hỏi mới"],
                note="Bot xác nhận đã reset",
            ),
        ],
    ),

    TestCase(
        id="TC-13",
        name="/direct → LLM trả lời thẳng bỏ qua clarify",
        category="commands",
        turns=[
            Turn(
                input="/direct Nghỉ?",
                expect_contains=["ngày", "phép"],
                expect_not_contains=["loại nghỉ", "BHYT"],
                note="/direct inject hint → LLM phải ANSWER ngay dù câu ngắn",
            )
        ],
    ),

    TestCase(
        id="TC-14",
        name="/ticket khi không có pending → hướng dẫn",
        category="commands",
        turns=[
            Turn(
                input="/ticket",
                expect_contains=["câu hỏi", "HR", "mô tả"],
                note="Không có pending → bot hướng dẫn nhập câu hỏi trước",
            )
        ],
    ),

    # ── EDGE CASES ─────────────────────────────────────────────────────────

    TestCase(
        id="TC-15",
        name="Multi-turn context — câu 2 refer câu 1",
        category="multi_turn",
        turns=[
            Turn(
                input="Công ty có chính sách hỗ trợ thi IELTS không?",
                expect_contains=["IELTS", "chứng chỉ", "hỗ trợ"],
                note="Turn 1",
            ),
            Turn(
                input="Mức thưởng cụ thể là bao nhiêu?",
                expect_contains=["IELTS", "thưởng"],
                note="Turn 2: bot phải nhớ context IELTS từ turn 1",
            ),
        ],
    ),

    TestCase(
        id="TC-16",
        name="Câu trả lời về luật VN chung → ANSWER + disclaimer",
        category="answer",
        turns=[
            Turn(
                input="Theo luật Việt Nam, nghỉ thai sản được mấy tháng?",
                expect_contains=["tháng", "thai sản"],
                note="Luật chung VN → ANSWER với disclaimer",
            )
        ],
    ),

    TestCase(
        id="TC-17",
        name="Tin nhắn rỗng → bot bỏ qua",
        category="edge",
        turns=[
            Turn(
                input="   ",
                expect_contains=[],
                note="Bot không reply cho tin rỗng (replies list sẽ rỗng)",
            )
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
    """Trả về (passed, danh sách lý do fail)."""
    reasons = []

    # Tin rỗng: không expect gì → pass nếu reply rỗng
    if not turn.expect_contains and not turn.expect_not_contains:
        return True, []

    lower = reply.lower()
    matched_any = any(kw.lower() in lower for kw in turn.expect_contains)
    if turn.expect_contains and not matched_any:
        reasons.append(f"Thiếu: {turn.expect_contains}")

    for kw in turn.expect_not_contains:
        if kw.lower() in lower:
            reasons.append(f"Có chứa từ không mong muốn: '{kw}'")

    return len(reasons) == 0, reasons


async def run_test(bot: PolicyBot, tc: TestCase, verbose: bool = True) -> bool:
    conv_id = f"test-{tc.id}"
    passed = True

    if verbose:
        print(f"\n{BOLD}{CYAN}[{tc.id}]{RESET} {tc.name} ({tc.category})")

    for i, turn in enumerate(tc.turns, 1):
        ctx = _MockTurnContext(conv_id, "Tester", turn.input)

        if turn.input.strip():
            await bot.on_message_activity(ctx)  # type: ignore[arg-type]

        reply = " ".join(ctx._replies).strip()

        # Nếu tin rỗng và không expect gì, pass luôn
        if not turn.input.strip() and not turn.expect_contains:
            if verbose:
                print(f"  Turn {i}: {DIM}(empty input — skipped){RESET} {GREEN}OK{RESET}")
            continue

        ok, reasons = _check(reply, turn)
        if not ok:
            passed = False

        if verbose:
            status = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
            print(f"  Turn {i}: {DIM}> {turn.input[:60]}{RESET}")
            print(f"          {DIM}< {reply[:120].replace(chr(10), ' ')}{RESET}")
            if turn.note:
                print(f"          {DIM}# {turn.note}{RESET}")
            print(f"          {status}")
            if not ok:
                for r in reasons:
                    print(f"          {RED}  ✗ {r}{RESET}")

    return passed


async def main(filter_str: str | None = None, case_id: str | None = None):
    bot = PolicyBot()

    cases = TEST_CASES
    if case_id:
        cases = [tc for tc in cases if tc.id.upper() == case_id.upper()]
    elif filter_str:
        cases = [tc for tc in cases if filter_str.lower() in tc.name.lower()
                 or filter_str.lower() in tc.category.lower()
                 or filter_str.lower() in tc.id.lower()]

    if not cases:
        print(f"{YELLOW}Không tìm thấy test case nào khớp.{RESET}")
        return

    total = len(cases)
    passed_count = 0
    failed_ids = []

    print(f"\n{BOLD}PolicyBot CLI Test Runner — {total} test case(s){RESET}")
    print("=" * 60)

    for tc in cases:
        # Reset conversation trước mỗi TC
        from policybot.conversation_log import clear_log
        from policybot.bot import _pending_escalation
        clear_log(f"test-{tc.id}")
        _pending_escalation.pop(f"test-{tc.id}", None)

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
    parser = argparse.ArgumentParser(description="PolicyBot CLI test runner")
    parser.add_argument("--filter", help="Lọc theo tên / category / ID (substring)")
    parser.add_argument("--case", help="Chạy đúng 1 test case theo ID, vd: TC-03")
    args = parser.parse_args()

    asyncio.run(main(filter_str=args.filter, case_id=args.case))
