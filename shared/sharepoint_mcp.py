"""MCP server — incident log on SharePoint Excel via Power Automate.

Tools:
  log_incident  — Append one incident row to SharePoint Excel

Required env vars:
  SHAREPOINT_LOG_WEBHOOK_URL  — PA flow to append row to SharePoint Excel
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

mcp = FastMCP(
    "sharepoint-log",
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


@mcp.tool()
async def log_incident(
    ticket_id: str,
    employee: str,
    department: str,
    issue_type: str,
    symptom: str,
    urgency: str,
    result_category: str,
    needs_admin: str,
    solution: str,
    steps_tried: str,
    result: str,
    escalated: str,
    escalation_reason: str,
    reference_source: str = "",
    note: str = "",
    table: str = "Table2",
) -> dict:
    """Append one incident record to SharePoint Excel via Power Automate.

    Call after EVERY case — both self-resolved and escalated.

    Args:
        ticket_id: Unique ticket ID — empty string "" if self-resolved
        employee: Full name of the employee (Nhân viên báo lỗi)
        department: Employee's department (Phòng ban)
        issue_type: Category (Phan mem / Phan cung / Ket noi / Bao mat / Khac) (Loại lỗi)
        symptom: Description of the issue (Triệu chứng)
        urgency: Thấp / Trung bình / Cao / Nghiêm trọng (Mức độ khẩn cấp)
        result_category: Classification result (Kết quả phân loại)
        needs_admin: Whether admin rights needed — Có / Không (Cần quyền quản trị?)
        solution: All steps YOU (the agent) guided user through. Never empty. (Giải pháp user đề xuất)
        result: "Tu xu ly thanh cong" or "Escalate HR/IT" (Kết quả)
        escalated: Whether escalated — Có / Không (Có chuyển cấp?)
        reference_source: Knowledge source used (optional) (Nguồn tra cứu)
        steps_tried: The final solution that resolved the issue — either the step the agent guided user through, or the solution HR/IT provided after resolving the escalated ticket (user reports back to agent). Never empty. (Giải pháp giải quyết được vấn đề)
        escalation_reason: Why case cannot be self-resolved — copy from send_teams_ticket. Empty ONLY if self-resolved. (Lý do cần chuyển cấp)
        note: Additional notes (optional) (Ghi chú)
        table: SharePoint Excel table name to write to (default: Table2)
    """
    log_url = os.getenv("SHAREPOINT_LOG_WEBHOOK_URL", "")
    if not log_url:
        return {"success": False, "error": "SHAREPOINT_LOG_WEBHOOK_URL not configured"}

    tz = ZoneInfo("Asia/Ho_Chi_Minh")
    timestamp = datetime.now(tz).strftime("%d/%m/%Y %H:%M")

    payload = {
        "table": table,
        "ticket_id": ticket_id,
        "timestamp": timestamp,
        "employee": employee,
        "department": department,
        "issue_type": issue_type,
        "symptom": symptom,
        "urgency": urgency,
        "result_category": result_category,
        "needs_admin": needs_admin,
        "reference_source": reference_source,
        "solution": solution,
        "steps_tried": steps_tried,
        "result": result,
        "escalated": escalated,
        "escalation_reason": escalation_reason,
        "note": note,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(log_url, json=payload)
            resp.raise_for_status()
        return {"success": True, "ticket_id": ticket_id}
    except httpx.HTTPError as e:
        return {"success": False, "error": str(e)}


# @mcp.tool()
# async def get_incident_log(
#     month: str = "",
#     department: str = "",
#     urgency: str = "",
# ) -> dict:
#     """Fetch incident log from SharePoint Excel via Power Automate for dashboard queries.
#
#     Args:
#         month: Filter by month (MM/YYYY), empty = all months
#         department: Filter by department name, empty = all departments
#         urgency: Filter by urgency level (Thấp/Trung bình/Cao/Nghiêm trọng), empty = all
#     """
#     read_url = os.getenv("SHAREPOINT_READ_WEBHOOK_URL", "")
#     if not read_url:
#         return {"success": False, "error": "SHAREPOINT_READ_WEBHOOK_URL not configured"}
#
#     filters = {}
#     if month:
#         filters["month"] = month
#     if department:
#         filters["department"] = department
#     if urgency:
#         filters["urgency"] = urgency
#
#     try:
#         async with httpx.AsyncClient(timeout=30.0) as client:
#             resp = await client.post(read_url, json=filters)
#             resp.raise_for_status()
#             data = resp.json()
#         rows = data.get("value", data) if isinstance(data, dict) else data
#         return {"success": True, "rows": rows, "count": len(rows)}
#     except httpx.HTTPError as e:
#         return {"success": False, "error": str(e)}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8003"))
    uvicorn.run(mcp.streamable_http_app(), host="0.0.0.0", port=port)
