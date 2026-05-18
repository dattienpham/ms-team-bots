"""RecruitBot — Recruitment support agent.

Commands:
  /post [N] <JD>   — draft N LinkedIn posts from JD text or file
  /addjob <id> <title>\n<JD content> — store a job description
  /jobs             — list stored jobs
  /reset            — clear conversation
  File attachment   — if a pending CV state exists, screen it against named job
                      otherwise prompt for which job
"""
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Awaitable, Callable

import aiohttp
from botbuilder.core import ActivityHandler, MessageFactory, TurnContext
from botbuilder.schema import ConversationReference

from agents.recruitbot.candidate_store import (
    CandidateRecord,
    find_duplicate,
    save_candidate,
    update_candidate_override,
)
from agents.recruitbot.compliance_checker import ComplianceError
from agents.recruitbot.pdpa_masker import mask_pii
from agents.recruitbot.cv_scorer import score_cv
from agents.recruitbot.daily_digest import get_yesterday_digest
from agents.recruitbot.file_reader import extract_text
from agents.recruitbot.job_store import add_job, get_job, list_jobs
from agents.recruitbot.post_drafter import generate_posts
from agents.recruitbot.post_store import PostRecord, log_post
from shared.anthropic_client import send_chat
from shared.conversation_log import add_entry, clear_log, get_log

WELCOME_MESSAGE = (
    "Xin chào! Tôi là **RecruitBot** — hỗ trợ quy trình tuyển dụng tại NOIS.\n\n"
    "**Lệnh có sẵn:**\n"
    "• `/post [số]` — soạn bài đăng LinkedIn từ JD\n"
    "• `/addjob <id> <tên vị trí>` rồi dòng tiếp theo paste JD — lưu JD\n"
    "• `/jobs` — xem danh sách vị trí đang tuyển\n"
    "• Upload file CV — sàng lọc và chấm điểm ứng viên\n"
    "• `/override <id> <phân loại> [lý do]` — HR override kết quả sàng lọc\n"
    "• `/reset` — xoá lịch sử trò chuyện"
)

_POST_CMD = re.compile(r"^/post(?:\s+(\d+))?(?:\s+(.*))?$", re.IGNORECASE | re.DOTALL)
_ADDJOB_CMD = re.compile(
    r"^/addjob\s+(\S+)\s+(.+?)\s*\n(.+)$", re.IGNORECASE | re.DOTALL
)
_OVERRIDE_CMD = re.compile(
    r"^/override\s+(\S+)\s+(Phù hợp|Cần xem xét|Không phù hợp)(?:\s+(.+))?$",
    re.IGNORECASE | re.DOTALL,
)

# Conversation state: pending CV awaiting job selection
# {conversation_id: {"cv_text": str, "cv_filename": str}}
_pending_cv: dict[str, dict] = {}

# Conversation references for proactive digest messaging
# {conversation_id: ConversationReference}
_hr_conv_refs: dict[str, ConversationReference] = {}

# Injectable file downloader — replace in tests
_file_downloader: Callable[[str, TurnContext], Awaitable[bytes]] | None = None


def set_file_downloader(fn: Callable[[str, TurnContext], Awaitable[bytes]] | None) -> None:
    global _file_downloader
    _file_downloader = fn


async def _default_download(url: str, turn_context: TurnContext) -> bytes:
    try:
        token = await turn_context.adapter._credentials.get_access_token()
        headers = {"Authorization": f"Bearer {token}"}
    except Exception:
        headers = {}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as resp:
            resp.raise_for_status()
            return await resp.read()


async def _download_file(url: str, turn_context: TurnContext) -> bytes:
    fn = _file_downloader or _default_download
    return await fn(url, turn_context)


async def _get_attachment_text(turn_context: TurnContext) -> tuple[str, str] | tuple[None, None]:
    """Return (text, filename) from first valid file attachment, or (None, None)."""
    for att in turn_context.activity.attachments or []:
        name = att.name or "file"
        url = None
        if isinstance(att.content, dict) and "downloadUrl" in att.content:
            url = att.content["downloadUrl"]
        elif att.content_url:
            url = att.content_url
        if url:
            try:
                file_bytes = await _download_file(url, turn_context)
                return extract_text(file_bytes, name), name
            except Exception as e:
                print(f"[recruitbot] attachment download error: {e}")
    return None, None


def _format_post_reply(result) -> str:
    lines = [f"✅ Đã soạn **{len(result.posts)}** bài đăng LinkedIn:\n"]
    for i, post in enumerate(result.posts, 1):
        tags = " ".join(post.hashtags)
        lines.append(f"---\n**Bài {i}** ({post.char_count} ký tự)\n\n{post.body}\n\n{tags}")
    lines.append("\n---\n📅 **Lịch đăng bài đề xuất:**")
    for i, slot in enumerate(result.schedule, 1):
        lines.append(f"**Bài {i}:** {slot.day} {slot.time_slot} — {slot.reason}")
    lines.append("\n_BD duyệt xong → HR đăng thủ công theo lịch trên._")
    return "\n".join(lines)


def _format_screening_result(result, cv_filename: str, job_id: str) -> str:
    badge = {"Phù hợp": "✅", "Cần xem xét": "🟡", "Không phù hợp": "❌"}.get(
        result.classification, "❓"
    )
    lines = [
        f"📄 **Kết quả sàng lọc:** {cv_filename} → {badge} **{result.classification}**",
        f"**Điểm tổng:** {result.total_score:.0f}/100  |  Vị trí: {job_id}",
        "",
        f"**Tóm tắt:** {result.summary}",
        "",
        "**Chi tiết điểm:**",
        f"• Kinh nghiệm (30%): {result.scores['experience'].score:.0f}/10 — {result.scores['experience'].reasoning}",
        f"• Kỹ năng (30%): {result.scores['hard_skills'].score:.0f}/10 — {result.scores['hard_skills'].reasoning}",
        f"• Học vấn (15%): {result.scores['education'].score:.0f}/10 — {result.scores['education'].reasoning}",
        f"• Ngoại ngữ (10%): {result.scores['language'].score:.0f}/10 — {result.scores['language'].reasoning}",
        f"• Văn hoá (15%): {result.scores['culture'].score:.0f}/10 — {result.scores['culture'].reasoning}",
    ]
    if result.salary_suggestion:
        lines += [
            "",
            f"💰 **Mức lương tham khảo:** {result.salary_suggestion}",
            f"_{result.salary_reasoning}_",
        ]
    if result.red_flags:
        lines += ["", "⚠️ **Dấu hiệu cần chú ý:**"]
        lines += [f"• {flag}" for flag in result.red_flags]
    lines += [
        "",
        "---",
        "📧 **Draft email xác nhận cho ứng viên:**",
        (
            f"Kính gửi {result.candidate_name or 'anh/chị'},\n\n"
            "Cảm ơn bạn đã ứng tuyển tại NOIS. "
            "CV của bạn đã được nhận và đang được xem xét. "
            "Chúng tôi sẽ phản hồi trong vòng 5 ngày làm việc.\n\n"
            "Trân trọng,\nĐội tuyển dụng NOIS"
        ),
        "_→ Copy và gửi email trên cho ứng viên khi sẵn sàng._",
    ]
    return "\n".join(lines)


class RecruitBot(ActivityHandler):
    """Recruitment support agent."""

    async def on_members_added_activity(self, members_added, turn_context: TurnContext) -> None:
        for member in members_added:
            if member.id != turn_context.activity.recipient.id:
                await turn_context.send_activity(MessageFactory.text(WELCOME_MESSAGE))

    async def on_message_activity(self, turn_context: TurnContext) -> None:
        text = TurnContext.remove_recipient_mention(turn_context.activity) or ""
        if not text and turn_context.activity.text:
            text = turn_context.activity.text
        user_message = (text or "").strip()
        conversation_id = turn_context.activity.conversation.id

        # Save conversation reference for proactive digest messaging
        _hr_conv_refs[conversation_id] = TurnContext.get_conversation_reference(
            turn_context.activity
        )

        # /reset
        if user_message.lower() == "/reset":
            clear_log(conversation_id)
            _pending_cv.pop(conversation_id, None)
            await turn_context.send_activity("Đã reset. Bạn có thể bắt đầu câu hỏi mới.")
            return

        # /jobs
        if user_message.lower() == "/jobs":
            await self._handle_jobs_command(turn_context)
            return

        # /addjob
        m_addjob = _ADDJOB_CMD.match(user_message)
        if m_addjob:
            await self._handle_addjob_command(turn_context, m_addjob)
            return

        # /override
        m_override = _OVERRIDE_CMD.match(user_message)
        if m_override:
            await self._handle_override_command(turn_context, m_override)
            return

        # /post
        m_post = _POST_CMD.match(user_message)
        if m_post:
            count = int(m_post.group(1)) if m_post.group(1) else 1
            inline_jd = (m_post.group(2) or "").strip()
            await self._handle_post_command(turn_context, count, inline_jd)
            return

        # File attachment — CV screening
        if turn_context.activity.attachments:
            file_text, filename = await _get_attachment_text(turn_context)
            if file_text:
                _pending_cv[conversation_id] = {
                    "cv_text": file_text,
                    "cv_filename": filename,
                }
                jobs = list_jobs()
                if jobs:
                    job_list = "\n".join(f"• `{j['job_id']}` — {j['title']}" for j in jobs)
                    await turn_context.send_activity(
                        f"📄 Nhận được CV **{filename}**.\n\n"
                        f"Đây là CV cho vị trí nào? Các vị trí đang tuyển:\n{job_list}\n\n"
                        "_Trả lời bằng job ID (vd: `BE-001`)_"
                    )
                else:
                    await turn_context.send_activity(
                        f"📄 Nhận được CV **{filename}**.\n\n"
                        "Chưa có vị trí nào được lưu. "
                        "Dùng `/addjob <id> <tên vị trí>\\n<JD>` để thêm vị trí trước."
                    )
                return

        # Pending CV → treat message as job ID reply
        pending = _pending_cv.get(conversation_id)
        if pending and user_message:
            job_id = user_message.strip()
            await self._handle_cv_screening(
                turn_context,
                pending["cv_text"],
                pending["cv_filename"],
                job_id,
                conversation_id,
            )
            _pending_cv.pop(conversation_id, None)
            return

        # Default: general LLM
        if not user_message:
            return
        add_entry(conversation_id, "user", user_message)
        await turn_context.send_activity({"type": "typing"})
        log = get_log(conversation_id)
        history = [
            {"role": "user" if e["role"] == "user" else "assistant", "content": e["text"]}
            for e in log
        ]
        system_path = os.getenv("RECRUIT_BOT_SYSTEM_PROMPT_FILE", "prompts/recruit-bot-system.md")
        try:
            with open(system_path, encoding="utf-8") as f:
                system_prompt = f.read()
        except (FileNotFoundError, OSError):
            system_prompt = (
                "Bạn là RecruitBot, hỗ trợ quy trình tuyển dụng tại NOIS. "
                "Trả lời câu hỏi về ứng tuyển, phỏng vấn, onboarding."
            )
        try:
            reply = await send_chat(history, system_prompt=system_prompt)
        except Exception as e:
            print(f"[recruitbot] LLM error: {e}")
            await turn_context.send_activity("Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại.")
            return
        add_entry(conversation_id, "bot", reply)
        await turn_context.send_activity(MessageFactory.text(reply))

    # ===== Command handlers =====

    async def _handle_jobs_command(self, turn_context: TurnContext) -> None:
        jobs = list_jobs()
        if not jobs:
            await turn_context.send_activity(
                "Chưa có vị trí nào. Dùng `/addjob <id> <tên>\\n<JD>` để thêm."
            )
            return
        lines = ["📋 **Danh sách vị trí đang tuyển:**"]
        for j in jobs:
            lines.append(f"• `{j['job_id']}` — {j['title']}")
        await turn_context.send_activity(MessageFactory.text("\n".join(lines)))

    async def _handle_addjob_command(
        self, turn_context: TurnContext, match: re.Match
    ) -> None:
        job_id = match.group(1).strip()
        title = match.group(2).strip()
        jd_text = match.group(3).strip()
        add_job(job_id, title, jd_text)
        reply = (
            f"✅ Đã lưu vị trí **{title}** (`{job_id}`).\n"
            "Bây giờ bạn có thể upload CV để sàng lọc."
        )
        conversation_id = turn_context.activity.conversation.id
        add_entry(conversation_id, "user", turn_context.activity.text or f"/addjob {job_id}")
        add_entry(conversation_id, "bot", reply)
        await turn_context.send_activity(reply)

    async def _handle_override_command(
        self, turn_context: TurnContext, match: re.Match
    ) -> None:
        candidate_id = match.group(1).strip()
        new_classification = match.group(2).strip()
        reason = (match.group(3) or "").strip()
        rec = update_candidate_override(candidate_id, new_classification, reason)
        if rec:
            name = rec.candidate_name or candidate_id
            reply = (
                f"✅ Đã override: **{name}** → **{new_classification}**"
                + (f"\nLý do: {reason}" if reason else "")
            )
        else:
            reply = (
                f"❌ Không tìm thấy ứng viên `{candidate_id}`.\n"
                "Kiểm tra lại ID từ kết quả sàng lọc (hiển thị trong tin nhắn lúc upload CV)."
            )
        conversation_id = turn_context.activity.conversation.id
        add_entry(conversation_id, "user", turn_context.activity.text or f"/override {candidate_id}")
        add_entry(conversation_id, "bot", reply)
        await turn_context.send_activity(reply)

    async def _handle_post_command(
        self, turn_context: TurnContext, count: int, inline_jd: str
    ) -> None:
        await turn_context.send_activity({"type": "typing"})
        jd_text = inline_jd
        if turn_context.activity.attachments:
            file_text, _ = await _get_attachment_text(turn_context)
            if file_text:
                jd_text = file_text
        if not jd_text.strip():
            await turn_context.send_activity(
                "Vui lòng paste nội dung JD sau lệnh `/post`, hoặc đính kèm file PDF/Word."
            )
            return
        try:
            result = await generate_posts(jd_text, count=count)
        except ComplianceError as e:
            violations_text = "\n".join(f"  • {v.label}: «{v.matched_text}»" for v in e.violations)
            await turn_context.send_activity(
                f"⚠️ **Nội dung JD vi phạm quy định:**\n{violations_text}\n\n"
                "Vui lòng chỉnh sửa JD trước khi soạn bài đăng."
            )
            return
        except Exception as e:
            print(f"[recruitbot] post error: {e}")
            await turn_context.send_activity("Không thể soạn bài đăng lúc này. Vui lòng thử lại.")
            return
        reply = _format_post_reply(result)
        conversation_id = turn_context.activity.conversation.id
        user_text = TurnContext.remove_recipient_mention(turn_context.activity) or ""
        add_entry(conversation_id, "user", user_text or f"/post {count} <JD>")
        add_entry(conversation_id, "bot", reply)
        now_iso = datetime.now(timezone.utc).isoformat()
        for post in result.posts:
            title = post.body.split("\n")[0][:80]
            log_post(PostRecord(
                post_id=str(uuid.uuid4()),
                job_id="",
                title=title,
                created_at=now_iso,
                status="draft",
                char_count=post.char_count,
            ))
        await turn_context.send_activity(MessageFactory.text(reply))

    async def _handle_cv_screening(
        self,
        turn_context: TurnContext,
        cv_text: str,
        cv_filename: str,
        job_id: str,
        conversation_id: str,
    ) -> None:
        job = get_job(job_id)
        if not job:
            await turn_context.send_activity(
                f"Không tìm thấy vị trí `{job_id}`. "
                "Dùng `/jobs` để xem danh sách hoặc `/addjob` để thêm."
            )
            return

        await turn_context.send_activity({"type": "typing"})

        # T5 — mask PII before sending CV text to LLM or storing
        cv_text, pii_found = mask_pii(cv_text)

        try:
            result = await score_cv(cv_text, job["jd_text"])
        except Exception as e:
            print(f"[recruitbot] scoring error: {e}")
            await turn_context.send_activity(
                "Không thể chấm điểm CV lúc này. Vui lòng thử lại."
            )
            return

        # T1 — duplicate detection (BR-7: warn HR, do not auto-reject)
        duplicate = find_duplicate(result.candidate_email) if result.candidate_email else None

        record = CandidateRecord(
            candidate_id=str(uuid.uuid4()),
            job_id=job_id,
            candidate_name=result.candidate_name,
            candidate_email=result.candidate_email,
            candidate_phone=result.candidate_phone,
            total_score=result.total_score,
            classification=result.classification,
            summary=result.summary,
            salary_suggestion=result.salary_suggestion,
            scoring_detail={
                k: {"score": v.score, "reasoning": v.reasoning}
                for k, v in result.scores.items()
            },
            source="upload",
            received_at=datetime.now(timezone.utc).isoformat(),
            cv_filename=cv_filename,
            red_flags=result.red_flags,
        )
        save_candidate(record)

        reply = _format_screening_result(result, cv_filename, job_id)

        if pii_found:
            reply += (
                "\n\n⚠️ **PDPA:** CV có thể chứa số CMND/CCCD/hộ chiếu — "
                "đã mask trước khi lưu."
            )

        if duplicate:
            dup_date = duplicate.received_at[:10]
            reply += (
                f"\n\n⚠️ **Re-applicant:** Ứng viên đã nộp đơn trước đây vào "
                f"{dup_date} (vị trí: {duplicate.job_id})."
            )

        add_entry(conversation_id, "user", f"[CV: {cv_filename} → {job_id}]")
        add_entry(conversation_id, "bot", reply)
        await turn_context.send_activity(MessageFactory.text(reply))

    async def send_daily_digest(self, adapter, app_id: str) -> None:
        """Send yesterday's digest to all known HR conversations."""
        text = get_yesterday_digest()
        for ref in list(_hr_conv_refs.values()):
            try:
                async def _callback(tc: TurnContext, _text: str = text) -> None:
                    await tc.send_activity(MessageFactory.text(_text))
                await adapter.continue_conversation(ref, _callback, app_id)
            except Exception as e:
                print(f"[digest] failed to send to conversation: {e}")
