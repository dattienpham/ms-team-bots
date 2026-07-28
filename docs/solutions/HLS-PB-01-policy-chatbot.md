# Giải pháp PolicyBot — Tra cứu chính sách nội bộ

> **Phiên bản:** 2.0 — 2026-05-14
> **Người phụ trách:** Bộ phận IT / AIQ Team
> **Đối tượng đọc:** Ban lãnh đạo, HR, IT, các bên liên quan

---

## 1. Vấn đề đang gặp phải

Mỗi ngày bộ phận HR nhận hàng chục câu hỏi lặp đi lặp lại từ nhân viên qua Teams, email, hoặc hỏi trực tiếp:

- *"Tôi còn bao nhiêu ngày phép?"*
- *"Công ty hỗ trợ thi chứng chỉ không?"*
- *"Chi phí công tác được thanh toán những khoản nào?"*
- *"Chính sách thưởng cuối năm tính như thế nào?"*

Những câu hỏi này có câu trả lời rõ ràng trong tài liệu nội bộ, nhưng HR vẫn phải trả lời thủ công — mất thời gian, dễ sót, thiếu nhất quán.

---

## 2. Giải pháp

**PolicyBot** là chatbot AI tích hợp thẳng vào **Microsoft Teams**, tự động trả lời các câu hỏi về chính sách và quy định nội bộ 24/7, chỉ chuyển sang HR khi thực sự cần.

Nhân viên nhắn tin tự nhiên bằng tiếng Việt — bot hiểu, tìm trong tài liệu nội bộ, và trả lời ngay.

---

## 3. Phạm vi hỗ trợ

PolicyBot trả lời các câu hỏi về:

- Nghỉ phép, nghỉ thai sản, nghỉ bệnh
- Chính sách thi chứng chỉ, thưởng, phụ cấp
- Quy trình công tác, thanh toán chi phí
- Bảo hiểm xã hội, bảo hiểm y tế
- Nội quy, quy chế lương thưởng công ty

---

## 4. Cách hoạt động

Khi nhân viên nhắn tin, PolicyBot xử lý theo 4 bước:

**Bước 1 — Hiểu câu hỏi**
Bot đọc toàn bộ lịch sử hội thoại để hiểu ngữ cảnh, không chỉ câu vừa gửi.

**Bước 2 — Tìm thông tin**
Tự động tìm kiếm trong kho tài liệu policy nội bộ đã được tải lên (file PDF). Chỉ trả lời dựa trên tài liệu thực — không bịa thông tin.

**Bước 3 — Quyết định cách phản hồi**
AI quyết định một trong 4 hướng:

| Tình huống | Bot làm gì |
|---|---|
| Có câu trả lời rõ trong tài liệu | Trả lời ngay, kèm nguồn tài liệu |
| Câu hỏi chưa rõ ý | Hỏi lại để hiểu đúng hơn |
| Cần xác nhận trước khi trả lời chi tiết | Tóm tắt lại ý và hỏi "Tôi hiểu đúng chưa?" |
| Ngoài phạm vi tài liệu | Đề xuất chuyển yêu cầu sang HR |

**Bước 4 — Chuyển sang HR khi cần**
Nếu bot không đủ thông tin để trả lời, nó hỏi nhân viên: *"Bạn có muốn gửi yêu cầu hỗ trợ trực tiếp không?"* Nếu đồng ý, hệ thống tự động gửi email đến HR kèm toàn bộ nội dung hội thoại.

---

## 5. Những gì bot KHÔNG làm

Để bảo vệ thông tin cá nhân, bot **không** cung cấp:

- Số lương cụ thể của từng cá nhân
- Số ngày phép còn lại của từng người
- Bất kỳ dữ liệu riêng tư nào từ hệ thống HR

Những câu hỏi này sẽ được chuyển trực tiếp sang HR.

---

## 6. Trải nghiệm người dùng

Nhân viên sử dụng như nhắn tin bình thường trong Teams:

```
Nhân viên:  "Công ty hỗ trợ thi chứng chỉ AWS không?"

PolicyBot:  Có! Theo chính sách chứng chỉ [Tài liệu 1], công ty hỗ trợ:
            • 100% phí thi lần đầu cho các chứng chỉ trong danh mục được duyệt
            • Thưởng thêm khi đạt chứng chỉ cấp cao
            Bạn muốn biết thêm về danh mục chứng chỉ được hỗ trợ không?
```

---

## 7. Hạ tầng và bảo mật

- **Nền tảng:** Microsoft Teams — nhân viên không cần cài thêm gì
- **Dữ liệu:** Lịch sử hội thoại lưu tạm 24 giờ, tự xóa sau đó
- **Tài liệu policy:** Lưu nội bộ, không gửi ra ngoài
- **AI:** Mô hình Claude (Anthropic) qua proxy bảo mật của công ty
- **Email escalation:** Gửi đến HR khi nhân viên xác nhận cần hỗ trợ

---

## 8. Lộ trình triển khai

### Giai đoạn 1 — Hiện tại

| Hạng mục | Trạng thái |
|---|---|
| Tính năng tra cứu policy + trả lời | Hoàn thành |
| Tự động gửi email HR khi escalate | Hoàn thành |
| Tải tài liệu policy vào hệ thống | Hoàn thành |
| Tích hợp MS Teams | Chờ Azure Bot registration |

**Việc cần làm trước go-live:**
- HR xác nhận danh sách và phiên bản tài liệu policy cuối cùng
- IT cấp Azure subscription để đăng ký bot trên Teams
- HR chạy bộ 20 câu hỏi mẫu, đánh giá chất lượng trả lời (mục tiêu ≥ 4/5)
- Xác nhận địa chỉ email HR nhận ticket escalation

### Giai đoạn 2 — Sau go-live (3–6 tháng)

- Kết nối trực tiếp hệ thống HRM thay vì email
- Lưu lịch sử hội thoại lâu dài hơn 24 giờ
- Dashboard theo dõi tỉ lệ tự trả lời, escalation, thời gian phản hồi
- Phản hồi 👍/👎 để cải thiện chất lượng

---

## 9. Rủi ro và cách xử lý

| Rủi ro | Khả năng | Cách xử lý |
|---|---|---|
| Bot trả lời sai policy | Trung bình | HR kiểm tra trước go-live; bot luôn cite nguồn tài liệu |
| Nhân viên hỏi thông tin cá nhân | Cao | Tự động chuyển sang HR, không trả lời |
| Email gửi HR bị lỗi | Thấp | Thông báo rõ cho nhân viên, liên hệ HR trực tiếp |
| Policy thay đổi, bot trả lời cũ | Trung bình | Quy trình cập nhật tài liệu định kỳ (IT + HR phối hợp) |

---

## 10. Chỉ số thành công (sau 3 tháng go-live)

| Chỉ số | Mục tiêu |
|---|---|
| Tỉ lệ câu hỏi được bot tự trả lời | ≥ 60% |
| Thời gian phản hồi trung bình | < 10 giây |
| Giảm workload Q&A của HR | ≥ 60% |
| Mức độ hài lòng nhân viên | ≥ 4/5 |
| Tỉ lệ phải chuyển sang HR | < 20% |
| Uptime trong giờ làm việc | > 99% |

---

## 11. Liên hệ

| Vai trò | Người phụ trách |
|---|---|
| Phát triển kỹ thuật | IT / AIQ Team |
| Xác nhận nội dung policy | HR |
| Phê duyệt triển khai | Ban lãnh đạo |
