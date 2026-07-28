"""MCP server — send IT support ticket to HR via Power Automate / MS Teams.

Tool: send_teams_ticket
  POST ticket payload to TEAMS_AUTOMATE_WEBHOOK_URL.
  Incident logging is handled separately by sharepoint-mcp.

Required env var:
  TEAMS_AUTOMATE_WEBHOOK_URL  — Power Automate "When HTTP request received" URL
"""
import os
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

mcp = FastMCP(
    "teams-ticket",
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


@mcp.tool()
async def send_teams_ticket(
    employee_name: str,
    department: str,
    symptom: str,
    urgency: str,
    steps_tried: list[str],
    escalation_reason: str,
    suggestion: str,
) -> dict:
    """Send an IT support escalation ticket to HR via MS Teams (Power Automate).

    Args:
        employee_name: Full name of the employee
        department: Employee's department
        symptom: Description of the issue
        urgency: One of: Thấp / Trung bình / Cao / Nghiêm trọng
        steps_tried: List of steps attempted, each item includes the step AND its result
                     e.g. ["Khởi động lại máy → vẫn lỗi", "Cập nhật driver → không thành công"]
        escalation_reason: Specific reason why the case cannot be self-resolved
                           e.g. "Màn hình vỡ vật lý, cần can thiệp phần cứng trực tiếp"
        suggestion: Specific recommended action for HR/IT/vendor — NOT generic
                    e.g. "Liên hệ nhà cung cấp DELL để bảo hành màn hình, SN: XYZ123"
    """
    webhook_url = os.getenv("TEAMS_AUTOMATE_WEBHOOK_URL", "")
    if not webhook_url:
        return {"success": False, "error": "TEAMS_AUTOMATE_WEBHOOK_URL not configured"}

    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    now = datetime.now(tz).strftime("%d/%m/%Y %H:%M")
    ticket_id = f"TCK-{uuid.uuid4().hex[:6].upper()}"

    payload = {
        "ticket_id": ticket_id,
        "timestamp": now,
        "employee": employee_name,
        "department": department,
        "symptom": symptom,
        "urgency": urgency,
        "steps_tried": " → ".join(steps_tried) if steps_tried else "Không có",
        "escalation_reason": escalation_reason,
        "suggestion": suggestion,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(webhook_url, json=payload)
            resp.raise_for_status()
        return {"success": True, "ticket_id": ticket_id}
    except httpx.HTTPError as e:
        return {"success": False, "error": str(e)}



if __name__ == "__main__":
    port = int(os.getenv("PORT", "8002"))
    uvicorn.run(mcp.streamable_http_app(), host="0.0.0.0", port=port)
