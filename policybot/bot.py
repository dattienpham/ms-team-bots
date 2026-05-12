"""PolicyBot state machine + Bot Framework ActivityHandler.

LLM-driven smart triage: 1 LLM call/turn, parse [TAG] from response,
route to ANSWER/CLARIFY/CONFIRM/ESCALATE.
"""
import asyncio
import os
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


# Lazy-init vector index (avoid loading embedding model at import time)
_vector_index = None


def _get_vector_index():
    global _vector_index
    if _vector_index is None:
        from policybot.vector_index import VectorIndex
        _vector_index = VectorIndex()
    return _vector_index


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

        # Retrieve chunks for the latest user query
        retrieved = []
        last_user = next(
            (e["text"] for e in reversed(log) if e["role"] == "user"),
            None,
        )
        if last_user:
            try:
                top_k = int(os.getenv("RAG_TOP_K", "3"))
                min_sim = float(os.getenv("RAG_MIN_SIMILARITY", "0.3"))
                retrieved = _get_vector_index().query(
                    last_user, k=top_k, min_similarity=min_sim
                )
            except Exception as e:
                print(f"[bot] retrieval error (continuing without chunks): {e}")
                retrieved = []

        try:
            reply = await send_chat(history, retrieved_chunks=retrieved)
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
