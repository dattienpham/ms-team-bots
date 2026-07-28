# Giải pháp Technical Support Agent — Tự khắc phục lỗi máy tính

> **Phiên bản:** 1.0 — 2026-07-02
> **Người phụ trách:** AIQ Team
> **Đối tượng đọc:** Ban lãnh đạo, HR, IT, các bên liên quan

---

## 1. Vấn đề đang gặp phải

Mỗi khi máy tính gặp lỗi, nhân viên NOIS thường phải:

- Tự tra Google — ra nhiều kết quả, không biết cái nào đúng cho máy NOIS
- Hỏi đồng nghiệp — mất thời gian cả hai người
- Hỏi HR — HR không có tài liệu SOP, phải tự phán đoán hoặc hỏi lại NCC/IT

Kết quả: lỗi đơn giản mất 10–30 phút để có hướng dẫn; HR bị phân tâm bởi các câu hỏi kỹ thuật ngoài chuyên môn; khi chuyển cấp lên NCC/IT, người nhận phải hỏi lại từ đầu vì thiếu ngữ cảnh; và không có kho lịch sử sự cố để học lại hay phân tích xu hướng.

---

## 2. Giải pháp

**Technical Support Agent** là chatbot AI chạy trên **cổng chat web nội bộ**, giúp nhân viên NOIS tự khắc phục lỗi máy tính ngay lập tức — không cần chờ HR, không cần tra Google.

Agent tra cứu **kho lịch sử sự cố nội bộ** và **Internet** để đưa ra hướng dẫn từng bước. Khi lỗi cần quyền quản trị hoặc vượt quá 3 lần thử, Agent tự động tổng hợp ticket đầy đủ ngữ cảnh và gửi cho HR qua MS Teams.

Sau mỗi ca xử lý thành công, Agent ghi lại vào kho lịch sử — tích lũy tri thức theo thời gian và cung cấp cho HR dashboard phân tích xu hướng sự cố.

---

## 3. Phạm vi hỗ trợ

Agent hỗ trợ các lỗi **phần mềm** nhân viên tự xử lý được:

- Không kết nối Wi-Fi, Bluetooth không ghép đôi
- Outlook / Teams không đăng nhập, lỗi Office cơ bản
- Trình duyệt chậm, đầy cache
- Máy khởi động chậm, quá nhiều app startup
- Cài đặt cá nhân sai (ngôn ngữ, hình nền, bàn phím)
- Cập nhật ứng dụng từ Microsoft Store

Các lỗi **cần quyền quản trị hoặc NCC** được phát hiện ngay ở bước phân loại và chuyển cấp sớm — không hướng dẫn tự làm:

- Cài/gỡ phần mềm ngoài Microsoft Store
- Cài lại / nâng cấp Windows
- Sửa Registry, Group Policy, cấu hình mạng
- Quản lý tài khoản, đặt lại mật khẩu domain
- Thay linh kiện phần cứng, nghi nhiễm mã độc

---

## 4. Cách hoạt động

Nhân viên mở cổng chat web, báo lỗi — Agent xử lý theo luồng sau:

**Bước 1 — Thu thập thông tin có cấu trúc**
Agent thu thập 5 trường: loại lỗi (phần cứng/phần mềm), mã thiết bị (nếu phần cứng), thời điểm xảy ra, triệu chứng, mức độ khẩn cấp. Hỏi bổ sung nếu thiếu.

**Bước 2 — Phân loại và kiểm tra quyền**
Agent xác định ngay lỗi có cần quyền quản trị không. Nếu cần → chuyển cấp ngay, không mất công thử. Nếu không → tiếp tục hướng dẫn.

**Bước 3 — Tra cứu**
Ưu tiên kho lịch sử sự cố nội bộ (các ca tương tự đã xử lý thành công); bổ sung bằng tra cứu Internet (dữ liệu được ẩn danh trước khi gửi ra ngoài). Luôn nêu nguồn.

**Bước 4 — Hướng dẫn tối đa 3 vòng**
Mỗi vòng = 1 giải pháp hoàn chỉnh (có thể nhiều bước). Agent hướng dẫn từng bước, xác nhận kết quả trước khi tiếp. Hiển thị đang ở vòng mấy / còn mấy vòng.

**Bước 5 — Kết thúc theo 3 hướng**

| Tình huống | Agent làm gì |
|---|---|
| Nhân viên tự xử lý xong | Ghi ca vào kho lịch sử sự cố tự động |
| Cần quyền / quá 3 vòng / không tìm ra giải pháp | Tổng hợp ticket → gửi HR qua MS Teams |
| Câu hỏi ngoài phạm vi kỹ thuật | Thông báo + gợi ý chuyển sang PolicyBot |

**Ca chuyển cấp — đóng vòng:**
Sau khi HR/IT xử lý xong, HR thông báo cho nhân viên. Nhân viên quay lại cổng chat web báo "đã xử lý" → Agent cùng nhân viên điền form đóng ca → ghi vào lịch sử sự cố.

---

## 5. Dashboard sự cố

Bất kỳ ai truy cập cổng chat web đều có thể hỏi Agent tổng hợp dữ liệu sự cố (không yêu cầu đăng nhập hay phân quyền ở giai đoạn 1):

```
HR:     "Tháng này lỗi gì nhiều nhất?"

Agent:  Top 3 lỗi tháng 7/2026:
        1. Không kết nối Wi-Fi — 12 ca (tự xử lý: 10, chuyển cấp: 2)
        2. Outlook không đăng nhập — 8 ca (tự xử lý: 7, chuyển cấp: 1)
        3. Máy khởi động chậm — 6 ca (tự xử lý: 6, chuyển cấp: 0)
        Tỉ lệ tự xử lý tổng: 88%. Xem dashboard đầy đủ tại...
```

Agent tạo dashboard và bản tóm tắt phân tích theo yêu cầu: theo loại lỗi, theo thiết bị, theo phòng ban, theo thời gian, tỉ lệ tự xử lý vs chuyển cấp.

> **Giai đoạn 1:** Không có phân quyền — toàn bộ dữ liệu dashboard hiển thị cho tất cả người dùng. RBAC (phân tách vai trò Nhân viên / HR) sẽ được bổ sung ở giai đoạn 2 khi IT Admin cung cấp nguồn định danh Azure AD.

---

## 6. Kho lịch sử sự cố — dữ liệu ghi lại

Mỗi ca đã xử lý (tự xử lý hoặc escalate) là 1 bản ghi với các trường sau:

| Trường | Bắt buộc? | Ai ghi |
|---|---|---|
| Mã sự cố (vd TSA-2026-0001) | Bắt buộc | Agent tự sinh |
| Thời điểm báo lỗi | Bắt buộc | Agent tự động |
| Nhân viên báo lỗi | Bắt buộc | Agent tự động |
| Phòng ban | Tuỳ chọn | Agent tự động |
| Loại lỗi (Phần cứng / Phần mềm) | Bắt buộc | Agent tự động |
| Mã thiết bị | Bắt buộc nếu phần cứng | Nhân viên nhập |
| Thời điểm xảy ra lỗi | Bắt buộc | Nhân viên nhập |
| Triệu chứng | Bắt buộc | Nhân viên nhập |
| Mức độ khẩn cấp | Bắt buộc | Nhân viên nhập |
| Kết quả phân loại | Bắt buộc | Agent tự động |
| Cần quyền quản trị? | Bắt buộc | Agent tự động |
| Nguồn tra cứu (mã bản ghi / URL) | Tuỳ (nếu có tra cứu) | Agent tự động |
| Số vòng hướng dẫn (0–3) | Bắt buộc | Agent tự động |
| Cách xử lý / giải pháp | Bắt buộc | Agent tự động (ca tự xử lý) / Nhân viên điền form (ca escalate) |
| Kết quả (Đã xử lý / Chuyển cấp HR) | Bắt buộc | Agent tự động |
| Có chuyển cấp? | Bắt buộc | Agent tự động |
| Mã ticket | Bắt buộc nếu chuyển cấp | Agent tự động |
| Người xử lý (Agent / HR / IT / NCC) | Bắt buộc | Agent tự động |
| Thời điểm đóng ca | Bắt buộc | Agent tự động |
| Cách ghi nhận (Agent tự động / Form nhân viên) | Bắt buộc | Agent tự động |
| Ghi chú | Tuỳ chọn | Nhân viên điền form |

**Ca tự xử lý:** Agent ghi toàn bộ tự động ngay khi nhân viên xác nhận xong.

**Ca escalate:** Ghi đầy đủ khi HR xử lý xong → nhân viên quay lại điền form đóng ca → Agent tổng hợp và lưu.

---

## 7. Những gì Agent KHÔNG làm

- **Tự thực thi sửa lỗi** — Agent chỉ hướng dẫn, không điều khiển từ xa hay chạy lệnh trên máy nhân viên
- **Hướng dẫn tác vụ cần quyền quản trị** — luôn chuyển cấp cho HR/IT
- **Trả lời câu hỏi chính sách / HR** — chuyển sang PolicyBot
- **Theo dõi tiến độ HR xử lý ticket real-time** — v1 không tích hợp ticketing system phía HR

---

## 8. Trải nghiệm người dùng

```
Nhân viên:  "Máy mình không kết nối được Wi-Fi từ sáng giờ"

Agent:      Để mình hỗ trợ, bạn cho mình biết thêm:
            • Thời điểm bắt đầu gặp lỗi?
            • Mức độ khẩn cấp (Thấp / Trung bình / Cao / Nghiêm trọng)?
            (Loại lỗi: Phần mềm — đã ghi nhận)

Nhân viên:  Từ 8h sáng, mức Cao vì đang cần họp online

Agent:      [Vòng 1/3 — nguồn: TSA-2026-0047]
            Thử các bước sau:
            1. Bấm vào icon Wi-Fi góc phải taskbar
            2. Tắt Wi-Fi → đợi 5 giây → bật lại
            3. Chọn lại mạng NOIS-Office và kết nối
            Bạn thử xong cho mình biết kết quả nhé.

Nhân viên:  Vẫn không được

Agent:      [Vòng 2/3 — nguồn: Microsoft Support]
            Thử reset network adapter:
            1. Mở Command Prompt (tìm "cmd" trong Start)
            2. Gõ: netsh winsock reset
            3. Khởi động lại máy
            ...
```

---

## 9. Hạ tầng và bảo mật

- **Giao diện:** Cổng chat web nội bộ — không cần cài thêm gì
- **Kênh chuyển cấp:** MS Teams — ticket gửi từ tài khoản dịch vụ chuyên dụng
- **Kho lịch sử sự cố:** Lưu nội bộ, mỗi ca là 1 bản ghi với ~20 trường dữ liệu
- **Tra cứu Internet:** Dữ liệu được ẩn danh (loại bỏ PII) trước khi gửi ra ngoài
- **AI:** Mô hình Claude (Anthropic) qua proxy bảo mật
- **Phân quyền:** Giai đoạn 1 — không có RBAC, dashboard mở cho tất cả người dùng; giai đoạn 2 — RBAC qua Azure AD (nhân viên chỉ thấy ca của mình, HR truy cập toàn bộ)

---

## 10. Lộ trình triển khai

### Giai đoạn 1 — Go-live

| Hạng mục | Bên chịu trách nhiệm | Trạng thái |
|---|---|---|
| Cổng chat web nội bộ + Agent | AIQ | Phát triển |
| Kho lịch sử sự cố (schema + DB) | AIQ | Phát triển |
| Tích hợp MS Teams (tài khoản dịch vụ) | HR Team | Chờ cấp tài khoản |
| RBAC định danh Nhân viên / HR | AIQ + IT Admin | Giai đoạn 2 |
| Chạy thử bộ test case (20 ca mẫu) | AIQ + HR | Chờ go-live |

**Việc cần làm trước go-live:**
- HR cấp tài khoản Teams chuyên dụng để nhận ticket
- IT Admin cấu hình nguồn định danh vai trò (Nhân viên / HR)
- HR + AIQ chạy bộ 20 ca mẫu, đánh giá chất lượng phân loại và hướng dẫn (mục tiêu ≥ 4/5)

### Giai đoạn 2 — Sau go-live (3–6 tháng)

- Bổ sung SOP nội bộ như nguồn tra cứu ưu tiên (khi có tài liệu)
- Tích hợp mã thiết bị với inventory system để tra thông tin máy tự động
- Dashboard HR nâng cao (lọc theo phòng ban, thiết bị hay hỏng, SLA chuyển cấp)
- Phản hồi 👍/👎 sau mỗi ca để cải thiện chất lượng hướng dẫn

---

## 11. Rủi ro và cách xử lý

| Rủi ro | Khả năng | Cách xử lý |
|---|---|---|
| Agent hướng dẫn sai, nhân viên làm hỏng máy | Thấp | Chỉ hướng dẫn tác vụ người dùng thường; tác vụ nguy hiểm luôn chuyển cấp |
| Kho lịch sử rỗng lúc đầu, hướng dẫn kém chính xác | Cao (ban đầu) | Fallback Internet; kho dày dần theo thời gian |
| Nhân viên không quay lại điền form đóng ca | Trung bình | HR chủ động nhắc khi thông báo đã xử lý xong |
| Tài khoản Teams dịch vụ chưa được cấp | Trung bình | Block luồng chuyển cấp — cần HR Team ưu tiên |
| PII lọt ra ngoài khi tra cứu Internet | Thấp | Bước ẩn danh bắt buộc trước khi gửi request |

---

## 12. Chỉ số thành công (sau 3 tháng go-live)

| Chỉ số | Mục tiêu |
|---|---|
| Tỉ lệ ca tự xử lý thành công (không escalate) | ≥ 70% |
| Thời gian nhận hướng dẫn đầu tiên | < 1 phút |
| Giảm số ca kỹ thuật dồn về HR | ≥ 60% |
| Tỉ lệ ca escalate có ticket đầy đủ ngữ cảnh | 100% |
| Tỉ lệ ca escalate được ghi lịch sử (form đóng ca) | ≥ 80% |
| Mức độ hài lòng nhân viên | ≥ 4/5 |

---

## 13. Liên hệ

| Vai trò | Người phụ trách |
|---|---|
| Phát triển kỹ thuật | AIQ Team |
| Cấp tài khoản Teams dịch vụ | HR Team |
| Cấu hình RBAC & hạ tầng | IT Admin |
| Phê duyệt triển khai | Ban lãnh đạo |
