"""Send HR ticket email — supports Microsoft Graph API and SMTP fallback."""
import html as html_module
import os
from datetime import datetime
from typing import TypedDict
from zoneinfo import ZoneInfo

from shared.conversation_log import format_log_for_ticket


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


async def _send_via_graph(subject: str, html_body: str, to_email: str) -> bool:
    """Send email via Microsoft Graph API (client credentials flow).

    Required env vars: GRAPH_TENANT_ID, GRAPH_CLIENT_ID, GRAPH_CLIENT_SECRET,
    GRAPH_SENDER_EMAIL.
    """
    import httpx

    tenant_id = os.getenv("GRAPH_TENANT_ID", "")
    client_id = os.getenv("GRAPH_CLIENT_ID", "")
    client_secret = os.getenv("GRAPH_CLIENT_SECRET", "")
    sender = os.getenv("GRAPH_SENDER_EMAIL", "")

    if not all([tenant_id, client_id, client_secret, sender]):
        return False

    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    async with httpx.AsyncClient(timeout=30.0) as client:
        token_resp = await client.post(token_url, data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default",
        })
        token_resp.raise_for_status()
        access_token = token_resp.json()["access_token"]

        mail_payload = {
            "message": {
                "subject": subject,
                "body": {"contentType": "HTML", "content": html_body},
                "toRecipients": [{"emailAddress": {"address": to_email}}],
            },
            "saveToSentItems": "false",
        }
        send_resp = await client.post(
            f"https://graph.microsoft.com/v1.0/users/{sender}/sendMail",
            json=mail_payload,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        send_resp.raise_for_status()
    return True


async def _send_via_smtp(subject: str, html_body: str, to_email: str) -> bool:
    """Send email via SMTP (STARTTLS on port 587)."""
    from aiosmtplib import SMTP, SMTPException

    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    if not smtp_user:
        print("[Ticket] SMTP_USER not configured")
        return False

    message = (
        f"From: PolicyBot <{smtp_user}>\r\n"
        f"To: {to_email}\r\n"
        f"Subject: {subject}\r\n"
        "MIME-Version: 1.0\r\n"
        "Content-Type: text/html; charset=utf-8\r\n\r\n"
        f"{html_body}"
    )

    try:
        async with SMTP(hostname=smtp_host, port=smtp_port, start_tls=True) as smtp:
            await smtp.login(smtp_user, smtp_pass)
            await smtp.sendmail(smtp_user, [to_email], message.encode("utf-8"))
        return True
    except (SMTPException, OSError) as err:
        print(f"[Ticket] SMTP error: {err}")
        return False


async def send_ticket_to_hr(ticket: TicketInfo) -> bool:
    """Send HR ticket. Tries Graph API first, falls back to SMTP."""
    hr_email = os.getenv("HR_EMAIL", "")
    if not hr_email:
        print("[Ticket] HR_EMAIL not configured")
        return False

    log_text = format_log_for_ticket(ticket["conversationId"])
    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    now = datetime.now(tz).strftime("%d/%m/%Y, %H:%M:%S")
    subject = f"[PolicyBot Ticket] Yêu cầu hỗ trợ từ {ticket['userName']} — {now}"
    html_body = build_ticket_html(ticket, log_text)

    if os.getenv("GRAPH_CLIENT_ID"):
        try:
            ok = await _send_via_graph(subject, html_body, hr_email)
            if ok:
                print(f"[Ticket] Sent via Graph API: {ticket['userName']}")
                return True
            print("[Ticket] Graph API missing config, falling back to SMTP...")
        except Exception as e:
            print(f"[Ticket] Graph API error: {e}, thử SMTP...")

    ok = await _send_via_smtp(subject, html_body, hr_email)
    if ok:
        print(f"[Ticket] Sent via SMTP: {ticket['userName']}")
    return ok
