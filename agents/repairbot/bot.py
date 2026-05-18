"""RepairBot — PC/laptop repair support chatbot."""
import os
import re
import time
from pathlib import Path

from botbuilder.core import ActivityHandler, MessageFactory, TurnContext
from botbuilder.schema import ChannelAccount

from shared.anthropic_client import send_chat
from shared.conversation_log import add_entry, clear_log, get_log
from shared.ticket_service import send_ticket_to_hr


WELCOME_MESSAGE = (
    "Xin chào! Tôi là **RepairBot** — hỗ trợ xử lý sự cố PC và laptop cá nhân.\n\n"
    "Mô tả sự cố bạn đang gặp, tôi sẽ hướng dẫn từng bước để tự khắc phục. "
    "Nếu vấn đề phức tạp hơn, tôi sẽ tạo ticket gửi IT/helpdesk thay bạn.\n\n"
    "Gõ **/reset** để bắt đầu hội thoại mới."
)

YES_INPUTS = {"có", "co", "yes", "y", "ok", "đồng ý", "dong y"}
NO_INPUTS = {"không", "khong", "no", "n", "huỷ", "huy", "cancel"}

_TAG_RE = re.compile(r"^\s*\[(ANSWER|CLARIFY|CONFIRM|ESCALATE)\]\s*", re.IGNORECASE)
_PENDING_ESCALATION_TTL = 5 * 60

# conversation_id → {userQuestion, botReply, createdAt}
_pending_escalation: dict[str, dict] = {}


def _load_system_prompt() -> str:
    prompt_path = Path(os.getenv(
        "REPAIR_BOT_SYSTEM_PROMPT_FILE",
        str(Path(__file__).resolve().parent.parent.parent / "prompts" / "repair-bot-system.md"),
    ))
    try:
        return prompt_path.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError):
        return (
            "Bạn là RepairBot, hỗ trợ nhân viên xử lý sự cố PC và laptop cá nhân. "
            "Hướng dẫn tự xử lý nếu vấn đề đơn giản, tạo ticket IT/helpdesk nếu phức tạp."
        )


class RepairBot(ActivityHandler):

    async def on_members_added_activity(
        self,
        members_added: list,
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

        if user_message.lower() == "/reset":
            clear_log(conversation_id)
            _pending_escalation.pop(conversation_id, None)
            await turn_context.send_activity("Đã reset. Mô tả sự cố mới của bạn.")
            return

        # TTL drop
        stale = _pending_escalation.get(conversation_id)
        if stale and time.time() - stale["createdAt"] > _PENDING_ESCALATION_TTL:
            _pending_escalation.pop(conversation_id, None)

        # Xử lý Có/Không khi đang chờ xác nhận escalate
        active = _pending_escalation.get(conversation_id)
        if active:
            lower = user_message.strip().lower()
            if lower in YES_INPUTS:
                _pending_escalation.pop(conversation_id, None)
                success = await send_ticket_to_hr({
                    "conversationId": conversation_id,
                    "userName": user_name,
                    "userQuestion": active["userQuestion"],
                    "botReply": active["botReply"],
                })
                await turn_context.send_activity(
                    "Đã gửi yêu cầu đến IT/helpdesk. Họ sẽ liên hệ bạn sớm nhất có thể."
                    if success
                    else "Không thể gửi yêu cầu lúc này. Vui lòng liên hệ IT trực tiếp."
                )
                return
            if lower in NO_INPUTS:
                _pending_escalation.pop(conversation_id, None)
                await turn_context.send_activity(
                    "OK, nếu cần hỗ trợ sau này bạn có thể nhắn lại bất kỳ lúc nào."
                )
                return
            _pending_escalation.pop(conversation_id, None)

        add_entry(conversation_id, "user", user_message)
        await turn_context.send_activity({"type": "typing"})

        log = get_log(conversation_id)
        history = [
            {"role": "user" if e["role"] == "user" else "assistant", "content": e["text"]}
            for e in log
        ]

        try:
            reply = await send_chat(history, system_prompt=_load_system_prompt())
        except Exception as e:
            print(f"[repairbot] LLM error: {e}")
            await turn_context.send_activity("Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại.")
            return

        add_entry(conversation_id, "bot", reply)

        m = _TAG_RE.match(reply)
        action = m.group(1).upper() if m else "ANSWER"
        body = reply[m.end():].strip() if m else reply.strip()

        if action == "ESCALATE":
            _pending_escalation[conversation_id] = {
                "userQuestion": user_message,
                "botReply": body,
                "createdAt": time.time(),
            }
            await turn_context.send_activity(MessageFactory.text(
                f"{body}\n\n---\n\n"
                "Bạn có muốn gửi yêu cầu đến IT/helpdesk không? (**Có** / **Không**)"
            ))
        else:
            await turn_context.send_activity(MessageFactory.text(body))
