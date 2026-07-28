# UC-TSA-01 — Technical Support Agent

> **Template version:** 1.1 | **Spec version:** 0.3 | **Ngày cập nhật:** 2026-07-02 | **Đối tượng đọc:** BA / PM / Dev lead

---

## Version Control

| Phiên bản | Ngày | Tác giả | Thay đổi |
|---------|------------|--------|---------|
| 0.1 | 2026-06-29 | AIQ | Bản sườn đầu tiên, dựng từ UC-SOP-01-Summary |
| 0.2 | 2026-07-01 | AIQ | Đổi mô hình tri thức: bỏ SOP PDF, Agent tra cứu **lịch sử sự cố + Internet**. Thêm: báo lỗi có cấu trúc, phân loại phát hiện chuyển cấp sớm (tác vụ cần quyền), quy tắc 3 vòng, chuyển cấp qua **ticket gửi HR trên MS Teams (tài khoản dịch vụ)**, ghi lịch sử sau khi khắc phục, **RBAC + dashboard phân tích cho HR** |
| 0.3 | 2026-07-02 | AIQ | Làm rõ định nghĩa **1 vòng = 1 giải pháp hoàn chỉnh** (BR-4, §6.2, §7). Bổ sung cơ chế đóng ca escalate: **HR thông báo cho nhân viên** trước khi nhân viên quay lại điền form (OOS-3, §6.2 bước 6c, §7 Hướng B, §11.6). |

---

## 1. Thông tin chung

| Mục | Nội dung |
|-----|----------|
| **Mã Use Case** | UC-TSA-01 |
| **Tên Use Case** | Technical Support Agent |
| **Phiên bản / Ngày** | 0.3 / 2026-07-02 |
| **Mục đích** | Giúp nhân viên NOIS tự khắc phục lỗi máy tính ngay trên **cổng chat web nội bộ**, thay vì phải liên lạc HR cho mọi lỗi. Agent dựa vào **lịch sử sự cố và Internet** để hướng dẫn, chỉ chuyển việc lên HR khi lỗi cần quyền quản trị hoặc sau 3 vòng vẫn chưa xử lý xong. Ngoài ra, Agent cung cấp cho HR báo cáo phân tích tổng hợp về các sự cố. |
| **Phạm vi** | Một Agent chạy trên **cổng chat web nội bộ**, trò chuyện 1:1 với người dùng, phân quyền theo vai trò (**RBAC**) cho 2 nhóm: Nhân viên và HR.<br>Nguồn tri thức là kho lịch sử sự cố nội bộ, bổ sung bằng tra cứu Internet (hiện chưa có tài liệu SOP).<br>Khi chuyển cấp, Agent gửi **ticket** cho HR bằng tin nhắn **MS Teams** từ một **tài khoản dịch vụ**. |
| **Tóm tắt** | Nhân viên báo lỗi có cấu trúc trên cổng chat web → Agent phân loại (kiểm tra ngay lỗi có cần quyền/chuyển cấp không) → tra cứu lịch sử + Internet → hướng dẫn từng bước (tối đa 3 vòng) → nếu cần quyền hoặc quá 3 vòng: tổng hợp ticket gửi HR qua MS Teams → khắc phục xong thì ghi vào lịch sử sự cố. HR có thể trò chuyện hỏi tổng hợp → Agent tạo dashboard + bản tóm tắt phân tích. |
| **Mô tả vấn đề** | HR **không có tài liệu SOP** hướng dẫn sửa chữa; mọi lỗi dù ngoài chuyên môn đều dồn về HR; chuyển cấp thiếu ngữ cảnh; chưa có kho lịch sử sự cố để tra cứu, học lại và phân tích xu hướng. |

---

## 2. Ngoài phạm vi (Out of scope)

| # | Hạng mục không nằm trong UC | Lý do / Ghi chú |
|---|-----------------------------|-----------------|
| OOS-1 | Tự thực thi sửa lỗi (điều khiển từ xa, chạy mã lệnh, đổi cấu hình máy, thao tác cần quyền quản trị) | Agent chỉ hướng dẫn/chuyển cấp, không tác động hệ thống |
| OOS-2 | Trả lời câu hỏi ngoài kỹ thuật (chính sách HR, nghỉ phép…) | Thuộc PolicyBot — chỉ gợi ý chuyển tiếp |
| OOS-3 | Tự động bám tiến độ HR xử lý ticket (trạng thái real-time, tự đóng ticket) | v1 không theo dõi phía HR; ca escalate được ghi lịch sử khi **HR thông báo cho nhân viên** xử lý xong → nhân viên quay lại điền **form đóng ca** (xem §6.2, §11.6) |
| OOS-4 | Hoạt động ngoài trò chuyện 1:1 (kênh nhóm, nhiều người) | v1 chỉ trò chuyện 1:1 giữa nhân viên và Agent trên cổng web |
| OOS-5 | Agent tự cấp/thu quyền, tạo tài khoản, cài phần mềm | Đây là các tác vụ cần quyền → luôn chuyển cấp cho HR/IT |

---

## 3. Stakeholders & Actor

### 3.1 Stakeholders

| Vai trò | Trách nhiệm |
|---------|-------------|
| **Primary Actor** | Nhân viên NOIS — báo lỗi có cấu trúc trên cổng chat web, làm theo hướng dẫn |
| **HR** | Nhận ticket chuyển cấp qua MS Teams; điều phối/xử lý các tác vụ cần quyền & liên hệ NCC/IT; trò chuyện hỏi tổng hợp sự cố (dashboard) |
| **IT / NCC** | Xử lý lỗi phần cứng và các tác vụ cần quyền được chuyển cấp (cài đặt, đổi cấu hình, thay linh kiện) |
| **Đội ngũ phát triển** | AIQ — xây dựng & vận hành Agent |
| **Quản trị hệ thống** | IT Admin — triển khai cổng web & Agent, quản lý tài khoản dịch vụ Teams, kho lịch sử & cấu hình RBAC |

### 3.2 Hệ thống / Công cụ tương tác

| Công cụ | Mục đích | Vai trò |
|---------|----------|---------|
| **Cổng chat web nội bộ** | Kênh trò chuyện 1:1 nhân viên ↔ Agent (báo lỗi, hướng dẫn); HR truy vấn dashboard | Sản phẩm chính (giao diện) |
| **MS Teams (tài khoản dịch vụ)** | Danh tính Agent gửi ticket chuyển cấp tới HR | Kênh chuyển cấp |
| **Kho lịch sử sự cố (Incident History DB)** | Lưu & tra cứu sự cố đã xử lý; nguồn cho dashboard | Nguồn tri thức nội bộ + phân tích |
| **Internet / tra cứu web** | Bổ sung hướng dẫn khi lịch sử chưa đủ | Nguồn tri thức ngoài |
| **LLM** | Hiểu mô tả lỗi, phân loại, tra cứu, soạn hướng dẫn/ticket, phân tích | Lõi xử lý |
| **Dashboard / phân tích** | Trực quan hoá & tóm tắt dữ liệu sự cố cho HR | Đầu ra phân tích |
| **RBAC / định danh** | Xác định vai trò người dùng (Nhân viên / HR) để phân quyền | Kiểm soát truy cập |

---

## 4. Pain Points

> **Bối cảnh:** Nhân viên NOIS gặp lỗi máy tính tự xoay xở qua Google / hỏi đồng nghiệp / hỏi HR; HR không có tài liệu SOP; không có kho lịch sử sự cố.

### PP1 — Không có hướng dẫn chính thống theo cấu hình NOIS
- **Vấn đề:** Tra Google ra nhiều kết quả, không biết cái nào đúng cho máy NOIS.
- **Tác động:** Mất 10–30 phút mà không chắc giải pháp, dễ làm sai.
- **Bị ảnh hưởng:** Nhân viên.

### PP2 — HR không có SOP/tài liệu để hướng dẫn
- **Vấn đề:** Khi được hỏi, HR cũng không có tài liệu chuẩn nên phải tự xoay hoặc hỏi lại NCC/IT.
- **Tác động:** Chậm, phụ thuộc kinh nghiệm cá nhân, không nhất quán.
- **Bị ảnh hưởng:** HR, nhân viên.

### PP3 — HR là đầu mối nhận mọi câu hỏi dù ngoài chuyên môn
- **Vấn đề:** Mọi lỗi nhỏ đều qua HR; HR không rành kỹ thuật.
- **Tác động:** HR bị phân tâm; nhân viên chờ lâu cho lỗi tự sửa được trong ít phút.
- **Bị ảnh hưởng:** HR, nhân viên.

### PP4 — Chuyển cấp không có ngữ cảnh
- **Vấn đề:** Người nhận phải hỏi lại từ đầu (máy gì, lỗi gì, đã thử gì).
- **Tác động:** Mất thêm thời gian cả hai bên.
- **Bị ảnh hưởng:** HR, IT/NCC, nhân viên.

### PP5 — Không có kho lịch sử sự cố để học lại & phân tích
- **Vấn đề:** Mỗi lần xử lý xong không lưu lại; lỗi lặp lại vẫn phải làm lại từ đầu; HR không có bức tranh tổng hợp.
- **Tác động:** Không tích lũy tri thức, không phát hiện được lỗi/thiết bị hay hỏng.
- **Bị ảnh hưởng:** HR, IT, nhân viên.

---

## 5. Giả định & Phụ thuộc

### 5.1 Giả định (Assumptions)

> Những điều dự án mặc định là đúng để hệ thống chạy được.

| # | Giả định | Hệ quả nếu sai |
|---|----------|----------------|
| A-1 | Kho lịch sử sự cố sẽ dày dần theo thời gian, đủ để tra cứu | Thời gian đầu chủ yếu dựa vào Internet nên gợi ý kém chính xác hơn |
| A-2 | NOIS cho phép Agent tra cứu Internet (sau khi đã ẩn danh dữ liệu) | Mất nguồn tra cứu ngoài, chỉ còn dựa vào lịch sử nội bộ |
| A-3 | Nhân viên chịu vào cổng chat web để báo lỗi (thay vì hỏi HR như cũ) | Ít người dùng, hệ thống không phát huy tác dụng |
| A-4 | NOIS có sẵn tài khoản Teams chuyên dụng để nhận ticket | Không gửi được ticket, luồng chuyển cấp không chạy |
| A-5 | Hệ thống biết được ai là Nhân viên, ai là HR (để phân quyền) | Không chặn được người không có quyền xem dashboard |

### 5.2 Phụ thuộc (Dependencies)

| # | Cần có | Bên chịu trách nhiệm |
|---|--------|----------------------|
| D-1 | Kho lưu lịch sử sự cố và thống nhất các trường dữ liệu cần lưu | AIQ |
| D-2 | Mô hình hạ tầng  | AIQ |
| D-3 | Tài khoản Teams chuyên dụng để gửi và nhận ticket | HR Team |

---

## 6. Workflow

### 6.1 As-Is (Hiện trạng)

**Kích hoạt:** Máy tính phát sinh lỗi.

| Bước | Tên bước | Actor | Mô tả |
|------|----------|-------|-------|
| 1 | Tự xoay xở | Nhân viên | Tra Google / hỏi đồng nghiệp |
| 2 | Hỏi HR | Nhân viên | Hỏi HR khi không tự giải quyết |
| 3 | HR tự xoay / hỏi NCC-IT | HR | Không có SOP nên tự phán đoán hoặc hỏi lại NCC/IT |
| 4 | Chuyển cấp | HR | Phần cứng → NCC (1–3 ngày); phần mềm/quyền → IT (vài giờ–1 ngày); không lưu lại lịch sử |

### 6.2 To-Be (Khi áp dụng Technical Support Agent)

**Kích hoạt:** Nhân viên mở cổng chat web báo lỗi.

| Bước | Tên bước | Actor | Mô tả |
|------|----------|-------|-------|
| 1 | Thông báo lỗi gặp phải kèm thông tin | Nhân viên | Loại lỗi (phần cứng/phần mềm); nếu phần cứng → yêu cầu mã thiết bị; thời điểm xảy ra; triệu chứng; mức độ khẩn cấp |
| 2 | Bổ sung thông tin | Agent | Hỏi thêm nếu thiếu trường bắt buộc |
| 3 | Phân loại + kiểm tra chuyển cấp sớm | Agent | Xác định: (a) lỗi có **cần quyền** không (cài Windows, thay đổi phần cứng, đổi cấu hình hệ thống… → xem §9.1); (b) mức khẩn cấp/an toàn. Nếu cần quyền hoặc nghiêm trọng → **chuyển cấp ngay** (nhảy tới bước 6b) |
| 4 | Tra cứu | Agent | Tra kho lịch sử sự cố tương tự trước, bổ sung bằng Internet; nêu nguồn |
| 5 | Hướng dẫn từng bước | Agent | Trình bày từng bước, xác nhận kết quả; lặp **tối đa 3 vòng** (1 vòng = 1 giải pháp hoàn chỉnh) |
| 6a | Giải quyết xong | Agent | Ghi sự cố vào lịch sử (triệu chứng, giải pháp, kết quả) |
| 6b | Chuyển cấp | Agent | Nếu cần quyền hoặc quá 3 vòng chưa xong → tổng hợp **ticket** gồm thông tin và gợi ý xử lý → gửi HR qua tài khoản dịch vụ Teams |
| 6c | Đóng ca escalate & ghi lịch sử | HR → Nhân viên | Sau khi HR/IT xử lý xong, **HR thông báo cho nhân viên** (qua MS Teams hoặc trực tiếp) biết vấn đề đã được xử lý → Nhân viên quay lại cổng chat web thông báo cho Agent "đã xử lý" → Agent cùng người dùng điền **form đóng ca** (cách xử lý, kết quả) → ghi vào lịch sử sự cố |
| 7 | Truy vấn tổng hợp (RBAC) | HR | *(Luồng phụ, độc lập)* HR trò chuyện hỏi tổng hợp dữ liệu sự cố → Agent tạo dashboard + bản tóm tắt phân tích |

### 6.3 So sánh As-Is vs To-Be

| Hoạt động | As-Is | To-Be |
|-----------|-------|-------|
| Nơi truy cập | Google / đồng nghiệp / hỏi HR | Cổng chat web nội bộ (1:1 với Agent) |
| Nguồn hướng dẫn | Không có; tự phán đoán | Kho lịch sử sự cố + tra cứu Internet |
| Thời gian nhận hướng dẫn | 10–30 phút hoặc lâu hơn | Dưới 1 phút |
| Phát hiện lỗi cần quyền | Sau khi mất công thử | Ngay ở bước phân loại → chuyển cấp sớm |
| Chuyển cấp có ngữ cảnh | HR chuyển tiếp thủ công, hỏi lại | Ticket tổng hợp sẵn gửi qua MS Teams |
| Lịch sử & phân tích | Không lưu | Ghi mọi ca đã xử lý + dashboard cho HR |

---

## 7. Quy trình xử lý của Agent

1. **Nhận báo lỗi có cấu trúc.** Loại lỗi; mã thiết bị (nếu phần cứng); thời điểm; triệu chứng; mức khẩn cấp.
2. **Bổ sung.** Hỏi thêm nếu thiếu trường bắt buộc — tối đa 1 lượt.
3. **Phân loại + kiểm tra chuyển cấp sớm.** Có cần quyền không? Có phần cứng vật lý không? Mức khẩn cấp? → nếu cần quyền / nghiêm trọng → chuyển cấp ngay.
4. **Tra cứu.** Ưu tiên kho lịch sử sự cố tương tự; bổ sung bằng Internet; luôn nêu nguồn (mã bản ghi / URL).
5. **Hướng dẫn từng bước (tối đa 3 vòng).** Xác nhận kết quả sau mỗi bước.
6. **Kết thúc theo 1 trong 3 hướng** (tuỳ kết quả xử lý ca này):
   - **Hướng A — Tự xử lý xong:** nhân viên làm theo hướng dẫn và hết lỗi → Agent ghi ca vào lịch sử sự cố (triệu chứng, giải pháp, kết quả). Kết thúc.
   - **Hướng B — Phải chuyển cấp lên HR:** áp dụng khi lỗi cần quyền quản trị, HOẶC đã hướng dẫn quá 3 vòng (mỗi vòng = 1 giải pháp hoàn chỉnh) vẫn chưa xong, HOẶC không tìm ra cách trong cả kho lịch sử lẫn Internet, HOẶC sự cố được nhận diện là cần sự hỗ trợ từ bên thứ 3 → Agent gom thông tin thành ticket và gửi HR qua tài khoản dịch vụ Teams kèm gợi ý xử lý hành động. Sau khi HR/IT xử lý xong, **HR thông báo cho nhân viên** biết vấn đề đã được xử lý → Nhân viên quay lại thông báo với Agent "đã xử lý" và điền form đóng ca → ghi ca vào lịch sử sự cố.
   - **Hướng C — Ngoài phạm vi:** câu hỏi không phải lỗi kỹ thuật (vd chính sách, nghỉ phép) → Agent báo là ngoài phạm vi và gợi ý chuyển sang PolicyBot. Kết thúc.
7. **Truy vấn tổng hợp (luồng phụ, chỉ vai trò HR).** Tạo dashboard + bản tóm tắt phân tích từ kho lịch sử.

```
   Báo lỗi có cấu trúc (cổng chat web)
        │
   Bổ sung ──> Phân loại + kiểm tra cần-quyền
        │
   ┌────┴───────────────────────────────┐
   ├─ Cần quyền / nghiêm trọng ─────────> Ticket HR (MS Teams)   ← chuyển cấp sớm
   ├─ Tự xử lý được:
   │     Tra cứu (lịch sử + Internet)
   │         └─ Hướng dẫn ×≤3 vòng ─┬─ Xong ──> Ghi lịch sử sự cố
   │                                └─ Chưa xong ──> Ticket HR (MS Teams)
   └─ Ngoài phạm vi ────────────────────> Gợi ý PolicyBot

   Ticket HR (MS Teams) ──> HR/IT xử lý xong ──> Nhân viên điền form đóng ca ──> Ghi lịch sử sự cố

   [Vai trò HR] Hỏi tổng hợp ──> Dashboard + bản tóm tắt phân tích
```

---

## 8. Thông số đầu vào & Nguồn dữ liệu

### 8.1 Cấu trúc báo lỗi (đầu vào từ nhân viên)

| Trường | Mô tả | Bắt buộc? |
|-------|-------|-----------|
| Loại lỗi | Phần cứng / phần mềm | Bắt buộc |
| Mã thiết bị | Chỉ khi là lỗi phần cứng | Bắt buộc nếu phần cứng |
| Thời điểm xảy ra | Khi nào bắt đầu gặp lỗi | Bắt buộc |
| Triệu chứng | Mô tả hiện tượng | Bắt buộc |
| Mức độ khẩn cấp | Thang mức (vd Thấp/Trung bình/Cao/Nghiêm trọng) | Bắt buộc |

### 8.2 Nguồn dữ liệu hệ thống

| Nguồn | Mô tả | Bắt buộc? |
|-------|-------|-----------|
| Kho lịch sử sự cố | Nguồn tra cứu chính + đầu vào dashboard | Bắt buộc |
| Internet / web | Nguồn tra cứu bổ sung | Bắt buộc |
| Tài khoản Teams | Kênh gửi ticket chuyển cấp | Bắt buộc |
| Nguồn định danh vai trò (RBAC) | Xác định Nhân viên / HR | Bắt buộc |

### 8.3 Cấu trúc kho lịch sử sự cố (template)

> Mỗi ca đã xử lý (tự xử lý hoặc escalate) là 1 dòng. File mẫu kèm dữ liệu ví dụ + sheet định nghĩa cột: [AIQ_UC-TSA-01_Lich-su-su-co_Template.xlsx](AIQ_UC-TSA-01_Lich-su-su-co_Template.xlsx).

| Cột | Ý nghĩa | Bắt buộc? |
|-----|---------|-----------|
| Mã sự cố | Mã định danh duy nhất của ca (vd TSA-2026-0001) | Bắt buộc |
| Thời điểm báo lỗi | Lúc nhân viên gửi báo lỗi trên cổng chat web | Bắt buộc |
| Nhân viên báo lỗi | Người mở ca | Bắt buộc |
| Phòng ban | Phòng ban của nhân viên | Tuỳ chọn |
| Loại lỗi | Phần cứng / Phần mềm | Bắt buộc |
| Mã thiết bị | Chỉ khi là lỗi phần cứng | Bắt buộc nếu phần cứng |
| Thời điểm xảy ra lỗi | Khi nào bắt đầu gặp lỗi | Bắt buộc |
| Triệu chứng | Mô tả hiện tượng | Bắt buộc |
| Mức độ khẩn cấp | Thấp / Trung bình / Cao / Nghiêm trọng | Bắt buộc |
| Kết quả phân loại | Tự xử lý / Cần quyền → chuyển cấp / Phần cứng → chuyển cấp / Ngoài phạm vi | Bắt buộc |
| Cần quyền quản trị? | Có / Không (xem §9.1) | Bắt buộc |
| Nguồn tra cứu (mã bản ghi/URL) | Nguồn Agent dùng để hướng dẫn | Tuỳ (nếu có tra cứu) |
| Số vòng hướng dẫn | 0–3 | Bắt buộc |
| Cách xử lý / giải pháp | Các bước đã làm để khắc phục | Bắt buộc |
| Kết quả | Đã xử lý / Chuyển cấp HR | Bắt buộc |
| Có chuyển cấp? | Có / Không | Bắt buộc |
| Mã ticket | Mã ticket nếu chuyển cấp (vd TCK-1023) | Bắt buộc nếu chuyển cấp |
| Người xử lý | Agent / HR / IT / NCC | Bắt buộc |
| Thời điểm đóng ca | Lúc ca được đóng | Bắt buộc |
| Cách ghi nhận | Agent tự động / Form nhân viên | Bắt buộc |
| Ghi chú | Thông tin thêm | Tuỳ chọn |

---

## 9. Business Rules

| # | Quy tắc | Tại sao quan trọng |
|---|---------|--------------------|
| BR-1 | Tra cứu ưu tiên kho lịch sử sự cố, bổ sung bằng Internet; luôn nêu nguồn (mã bản ghi / URL) | Truy vết, tin cậy, tận dụng tri thức đã tích luỹ |
| BR-2 | Tác vụ **cần quyền quản trị/quyền hệ thống** (xem §9.1) → KHÔNG hướng dẫn tự làm, chuyển cấp ngay | An toàn, đúng thẩm quyền, tránh nhân viên tự thao tác rủi ro |
| BR-3 | Lỗi phần cứng cần can thiệp vật lý → cảnh báo an toàn + chuyển cấp | An toàn cho nhân viên & thiết bị |
| BR-4 | Tối đa **3 vòng** hướng dẫn (1 vòng = 1 giải pháp hoàn chỉnh, có thể gồm nhiều bước); sau 3 vòng chưa xong → chuyển cấp | Tránh vòng lặp vô ích, chuyển đúng người kịp thời |
| BR-5 | Chuyển cấp = tổng hợp **ticket chuẩn** gửi HR qua tài khoản dịch vụ trên MS Teams | Chuyển cấp có ngữ cảnh, một đầu mối nhất quán |
| BR-6 | Khắc phục thành công → ghi sự cố vào lịch sử (triệu chứng, giải pháp, kết quả); ca tự xử lý Agent ghi tự động, ca escalate ghi qua **form nhân viên điền** sau khi HR/IT xử lý xong | Tích lũy tri thức cho lần sau + phân tích, đóng vòng cho cả ca escalate |
| BR-7 | **RBAC:** chỉ vai trò HR (và vai trò được cấp) truy cập tổng hợp/dashboard; nhân viên chỉ thấy sự cố của mình | Bảo mật dữ liệu, đúng vai trò |
| BR-8 | Dữ liệu gửi ra Internet phải ẩn danh (không lộ PII/thông tin nhạy cảm) | Tuân thủ PDPD, an toàn dữ liệu nội bộ |

**Tiêu chí một lỗi được chuyển cấp HR:** (1) là tác vụ cần quyền (§9.1); (2) phần cứng cần can thiệp vật lý; (3) tài khoản/an ninh; (4) đã qua 3 vòng chưa xong; (5) mức khẩn cấp nghiêm trọng / có rủi ro an toàn.

### 9.1 Danh mục tác vụ CẦN QUYỀN → chuyển cấp cho HR ngay (không hướng dẫn tự làm)

> Cơ sở: thao tác cần quyền quản trị cục bộ (local administrator) / quyền hệ thống trên Windows; nhân viên là người dùng thường (standard user) không đủ quyền. Agent phát hiện ở bước phân loại và chuyển cấp sớm (BR-2).

| Nhóm | Tác vụ ví dụ | Vì sao cần quyền |
|------|--------------|------------------|
| Cài đặt phần mềm/trình điều khiển | Cài/gỡ/cập nhật ứng dụng, trình điều khiển ngoài Microsoft Store | Cần quyền quản trị cục bộ để ghi vào hệ thống |
| Hệ điều hành | Cài lại / nâng cấp Windows, tạo lại ảnh máy, cập nhật hệ điều hành lớn | Thay đổi cấp hệ thống |
| Mạng | Đổi IP tĩnh/DNS, cấu hình VPN/proxy/tường lửa, cài chứng chỉ mạng | Cần quyền quản trị mạng/máy |
| Tài khoản & quyền | Tạo/sửa/xoá tài khoản, đổi quyền, đặt lại mật khẩu domain/Entra ID, cấp lại MFA | Quản trị định danh |
| Ổ đĩa & mã hoá | Định dạng/phân vùng ổ đĩa, bật/tắt BitLocker | Thao tác cấp thiết bị |
| Cấp quyền truy cập | Cấp/thu quyền thư mục, ứng dụng, giấy phép sử dụng | Quản trị tài nguyên/RBAC |
| Phần cứng vật lý | Thay các loại linh kiện/RAM/ổ cứng/pin/màn hình, kiểm tra linh kiện | Cần NCC/kỹ thuật, an toàn |
| An ninh | Nghi nhiễm mã độc, tài khoản bị khoá, sự cố an ninh | Cần đội chuyên trách |

> **Ngược lại** — các tác vụ ở phạm vi người dùng (Agent được hướng dẫn tự làm): kết nối Wi-Fi có sẵn, ghép Bluetooth, xoá bộ nhớ đệm/khởi động lại ứng dụng hoặc máy, đổi cài đặt cá nhân (hình nền, ngôn ngữ, bàn phím), cập nhật ứng dụng từ Microsoft Store, đăng nhập lại tài khoản, xử lý lỗi Office cơ bản.

---

## 10. Validation & Constraints

| # | Quy tắc | Mô tả | Xử lý |
|---|-------|-------|-------|
| V-1 | Thiếu trường bắt buộc | Không đủ thông tin phân loại | Hỏi bổ sung, giới hạn số lượt |
| V-2 | Lỗi phần cứng nhưng thiếu mã thiết bị | Không định danh được thiết bị | Bắt buộc hỏi mã thiết bị trước khi tiếp |
| V-3 | Không tìm thấy trong lịch sử lẫn Internet | Không có hướng dẫn tin cậy | Thông báo + chuyển cấp, đánh dấu để làm giàu lịch sử |
| V-4 | Lỗi nguy hiểm an toàn (vd pin phồng) | Cần cảnh báo trước | Cảnh báo an toàn + chuyển cấp ưu tiên |
| V-5 | Người hỏi không có quyền xem tổng hợp | Nhân viên truy vấn dashboard | Từ chối theo RBAC, chỉ trả về sự cố của chính họ |
| V-6 | Quá 3 vòng hướng dẫn | Vượt ngưỡng tự phục vụ | Dừng hướng dẫn, chuyển sang chuyển cấp |

---

## 11. UI/UX

### 11.1 Trò chuyện 1:1 với Agent (cổng chat web)
Nhân viên nhắn báo lỗi; Agent phản hồi bổ sung & hướng dẫn theo lượt.

### 11.2 Biểu mẫu/luồng báo lỗi có cấu trúc
Thu thập đủ 5 trường (loại lỗi, mã thiết bị nếu phần cứng, thời điểm, triệu chứng, mức khẩn cấp) — dạng biểu mẫu hoặc hỏi tuần tự.

### 11.3 Hướng dẫn từng bước
Trình bày từng bước rõ ràng; xác nhận kết quả trước khi sang bước tiếp; hiển thị đang ở vòng mấy / còn mấy vòng.

### 11.4 Ticket chuyển cấp (gửi HR)
Tổng hợp: thông tin thiết bị + triệu chứng + mức khẩn cấp + các bước đã thử + lý do chuyển cấp; gửi tới HR qua tài khoản dịch vụ trên MS Teams.

### 11.5 Dashboard cho HR (RBAC)
HR trò chuyện hỏi tổng hợp → Agent trả về dashboard (số ca, theo loại/thiết bị/thời gian, tỉ lệ tự xử lý vs chuyển cấp…) + bản tóm tắt phân tích.

### 11.6 Form đóng ca escalate (nhân viên điền)
Sau khi HR/IT xử lý xong, **HR thông báo cho nhân viên** (qua MS Teams hoặc trực tiếp) biết vấn đề đã được xử lý. Nhân viên quay lại cổng chat web thông báo với Agent "đã xử lý" → Agent cùng nhân viên điền form đóng ca: cách đã xử lý, kết quả (đã xong/chưa), ghi chú → ghi vào lịch sử sự cố. Thông tin ca (thiết bị, triệu chứng, các bước đã thử) được điền sẵn từ ticket, nhân viên chỉ bổ sung phần kết quả.

---

## 12. Requirements

### 12.1 Functional Requirements

| ID | Tính năng | Ưu tiên |
|----|-----------|---------|
| F-1 | Nhận báo lỗi có cấu trúc trên cổng chat web (5 trường) | Bắt buộc |
| F-2 | Hỏi bổ sung trường còn thiếu | Bắt buộc |
| F-3 | Phân loại + phát hiện chuyển cấp sớm (tác vụ cần quyền / nghiêm trọng) | Bắt buộc |
| F-4 | Tra cứu kho lịch sử sự cố + Internet, nêu nguồn | Bắt buộc |
| F-5 | Hướng dẫn từng bước có xác nhận, giới hạn 3 vòng | Bắt buộc |
| F-6 | Tổng hợp ticket & gửi HR qua tài khoản dịch vụ MS Teams | Bắt buộc |
| F-7 | Ghi sự cố vào lịch sử sau khi khắc phục thành công (ca tự xử lý) | Bắt buộc |
| F-7b | Khi sự cố được xử lý xong nhân viên báo "đã fix", sẽ tạo Form đóng ca cho nhân viên điền → ghi lịch sử (ca chuyển cấp) | Bắt buộc |
| F-8 | RBAC phân quyền Nhân viên / HR | Bắt buộc |
| F-9 | Tạo dashboard + bản tóm tắt phân tích cho HR | Bắt buộc |
| F-10 | Ẩn danh dữ liệu trước khi gửi Internet | Nên có |
| F-11 | Gợi ý chuyển PolicyBot khi ngoài phạm vi | Nên có |

### 12.2 Non-functional Requirements

- **Tốc độ:** Hướng dẫn đầu tiên trong dưới 1 phút.
- **Tin cậy:** Tra cứu có nguồn (mã bản ghi / URL); ngưỡng chính xác cần chốt.
- **Bảo mật:** RBAC chặt; ẩn danh dữ liệu gửi Internet; tuân thủ PDPD.
- **Mở rộng:** Kho lịch sử lớn dần không cần sửa luồng xử lý; có thể bổ sung SOP sau này như nguồn ưu tiên.
- **Vận hành:** Ghi mọi ca đã xử lý; thu thập số liệu phân tích mức độ sử dụng.
- **Tích hợp:** Cổng chat web nội bộ + MS Teams (kênh chuyển cấp) trên tenant M365 của NOIS + kho lịch sử.

---

## 13. Acceptable Criteria

| # | Tiêu chí | Hành vi mong đợi |
|---|----------|-------------------|
| 1 | Báo lỗi có cấu trúc (F-1, V-1) | Thiếu mã thiết bị cho lỗi phần cứng → Agent hỏi bổ sung trước khi phân loại |
| 2 | Chuyển cấp sớm khi cần quyền (F-3, BR-2) | "Cần cài lại Windows" → không hướng dẫn tự làm, tổng hợp ticket gửi HR ngay |
| 3 | Tra cứu lịch sử + Internet (F-4) | "Máy không kết nối Wi-Fi" → tra lịch sử tương tự trước, bổ sung Internet, hướng dẫn có nêu nguồn |
| 4 | Giới hạn 3 vòng (F-5, BR-4) | Sau 3 vòng chưa xong → dừng, chuyển cấp qua ticket |
| 5 | Ticket qua MS Teams (F-6, BR-5) | Ticket đầy đủ ngữ cảnh được gửi tới HR từ tài khoản dịch vụ |
| 6 | Ghi lịch sử (F-7, BR-6) | Khắc phục xong → 1 bản ghi sự cố được lưu (triệu chứng, giải pháp, kết quả) |
| 7 | RBAC (F-8, BR-7, V-5) | Nhân viên hỏi tổng hợp toàn công ty → bị từ chối; HR hỏi → nhận dashboard |
| 8 | Dashboard (F-9) | HR hỏi "tháng này lỗi gì nhiều nhất" → biểu đồ + bản tóm tắt phân tích |

---

## 14. Phụ lục — Glossary

| Thuật ngữ | Định nghĩa |
|-----------|-----------|
| **Phân loại (Triage)** | Phân loại lỗi để chọn nhánh xử lý phù hợp |
| **Chuyển cấp (Escalate)** | Chuyển vấn đề lên HR/IT/NCC khi vượt khả năng tự xử lý hoặc cần quyền |
| **Ticket** | Bản tổng hợp thông tin sự cố Agent gửi HR qua MS Teams khi chuyển cấp |
| **Tài khoản dịch vụ** | Tài khoản chuyên dụng trên MS Teams làm danh tính gửi ticket |
| **Cổng chat web** | Giao diện trò chuyện nội bộ nhân viên dùng để tương tác với Agent |
| **Kho lịch sử sự cố** | CSDL các ca đã xử lý; nguồn tra cứu + phân tích |
| **RBAC** | Role-Based Access Control — phân quyền theo vai trò (Nhân viên / HR) |
| **Tác vụ cần quyền** | Thao tác đòi hỏi quyền quản trị/quyền hệ thống → luôn chuyển cấp (xem §9.1) |
| **NCC** | Nhà cung cấp (xử lý phần cứng) |
| **PolicyBot** | Agent xử lý câu hỏi chính sách/HR (ngoài phạm vi UC này) |
| **PDPD** | Nghị định bảo vệ dữ liệu cá nhân |

---

*— End of UC-TSA-01 v0.2 —*
*Để đề xuất chỉnh sửa, liên hệ AIQ.*
