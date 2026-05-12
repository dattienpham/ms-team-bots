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
