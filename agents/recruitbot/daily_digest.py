"""Build daily candidate digest report text."""
from datetime import date, timedelta
from agents.recruitbot.candidate_store import CandidateRecord, get_candidates_for_date


def build_digest(candidates: list[CandidateRecord]) -> str:
    """Build digest text for a list of candidates from one day."""
    if not candidates:
        return "📋 **Báo cáo hàng ngày:** Không có hồ sơ mới hôm qua."

    phu_hop = [c for c in candidates if c.classification == "Phù hợp"]
    can_xem = [c for c in candidates if c.classification == "Cần xem xét"]
    khong = [c for c in candidates if c.classification == "Không phù hợp"]

    lines = [
        f"📋 **Báo cáo tuyển dụng — {date.today().strftime('%d/%m/%Y')}**",
        (
            f"Tổng: **{len(candidates)}** hồ sơ | "
            f"✅ Phù hợp: **{len(phu_hop)}** | "
            f"🟡 Cần xem xét: **{len(can_xem)}** | "
            f"❌ Không phù hợp: **{len(khong)}**"
        ),
        "",
    ]

    if phu_hop:
        lines.append("**✅ Phù hợp — đề xuất phỏng vấn:**")
        for c in phu_hop:
            salary_note = (
                f" — Lương tham khảo: {c.salary_suggestion}" if c.salary_suggestion else ""
            )
            lines.append(
                f"• **{c.candidate_name}** ({c.job_id}) — {c.total_score:.0f}/100{salary_note}"
            )
            lines.append(f"  _{c.summary}_")
        lines.append("")

    if can_xem:
        lines.append("**🟡 Cần xem xét:**")
        for c in can_xem:
            lines.append(f"• {c.candidate_name} ({c.job_id}) — {c.total_score:.0f}/100")
        lines.append("")

    if khong:
        lines.append("**❌ Không phù hợp** _(HR xác nhận trước khi từ chối)_:")
        for c in khong:
            lines.append(f"• {c.candidate_name} ({c.job_id}) — {c.total_score:.0f}/100")

    return "\n".join(lines)


def get_yesterday_digest() -> str:
    yesterday = date.today() - timedelta(days=1)
    return build_digest(get_candidates_for_date(yesterday))
