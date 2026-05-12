"""Welcome message shown when user is first added to bot chat (FR-13)."""

WELCOME_MESSAGE = "\n".join([
    "Xin chào! Tôi là **PolicyBot** — trợ lý tra cứu chính sách nội bộ NOIS.",
    "",
    "Bạn có thể hỏi tôi bất kỳ câu hỏi nào về policy, quy trình HR, hoặc guideline công ty.",
    "",
    "**Cách tôi hoạt động:**",
    "- Câu hỏi rõ ràng → tôi trả lời ngay",
    "- Câu hỏi mơ hồ → tôi sẽ hỏi lại để làm rõ",
    "- Câu vượt phạm vi tài liệu → tôi đề xuất gửi yêu cầu cho HR",
    "",
    "**Lệnh hỗ trợ:**",
    "- **/reset** — Bắt đầu cuộc trò chuyện mới",
    "- **/ticket** — Gửi yêu cầu hỗ trợ trực tiếp cho HR",
    "- **/direct <câu hỏi>** — Trả lời thẳng, không clarify",
    "",
    "**Lưu ý về dữ liệu:** Lịch sử hội thoại của bạn được lưu tạm 24h trong bộ nhớ bot, "
    "và được đưa vào ticket HR khi bạn xác nhận escalate. Gõ **/reset** để xoá lịch sử "
    "hội thoại hiện tại.",
])
