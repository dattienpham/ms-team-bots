# Policy Supporting Chatbot — Use Case Spec

## Version Control

| Version | Date       | Author           | Changes                                                                                                                                                                            |
| ------- | ---------- | ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.1     | 2026-04-28 | [Tên người soạn] | Initial draft                                                                                                                                                                      |
| 0.2     | 2026-05-11 | Dat Pham Tien    | Bổ sung HITL Clarification flow (làm rõ ý → confirm → trả output policy). Fill các `[CHỜ XÁC NHẬN]` bằng giá trị estimate / quyết định kỹ thuật mặc định, đánh dấu rõ phần cần validate. |
| 0.3     | 2026-05-11 | Dat Pham Tien    | Refactor sang **LLM-driven smart triage**: 1 LLM call/turn, LLM trả tag `[ANSWER]/[CLARIFY]/[CONFIRM]/[ESCALATE]`, bot route theo tag. Bỏ pending clarification state + retry counter + keyword escalation. System prompt tách ra `prompts/policy-bot-system.md`. Backend đổi từ AIQuinta sang Anthropic SDK (Claude Sonnet 4.6). |

---

## 1. Thông tin chung

| Mục                                  | Nội dung                                                                                                                                                                                                                                                                                                                       |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Use Case ID**                      | UC-PB-01                                                                                                                                                                                                                                                                                                                       |
| **Tên Use Case**                     | Tra cứu chính sách nội bộ qua MS Teams với LLM-driven smart triage (HITL chỉ khi cần) — tự động escalate đến HR khi câu hỏi vượt phạm vi tài liệu                                                                                                                                                                              |
| **Phiên bản / Ngày**                 | 0.3 / 2026-05-11                                                                                                                                                                                                                                                                                                               |
| **Mục đích**                         | Xây dựng chatbot trên MS Teams cho nhân viên NOIS để tra cứu chính sách / quy trình HR / guideline công ty bằng tiếng Việt. Bot **để LLM tự quyết định** khi nào trả lời thẳng, khi nào cần làm rõ ý (HITL), khi nào confirm trước khi trả lời chi tiết, khi nào escalate — thông qua 4 tag marker. Câu đơn giản trả lời ngay; chỉ câu mơ hồ mới clarify. Khi vượt phạm vi tài liệu, bot tạo ticket vào HRM (`hrm.nois.vn`). |
| **Phạm vi**                          | Bot chạy trên Microsoft Teams (single tenant NOIS), backend Node.js (BotFramework + restify), tích hợp **Anthropic SDK** (Claude Sonnet 4.6 qua proxy `ANTHROPIC_BASE_URL`) và HRM nội bộ. Phase 1 escalate qua email SMTP. Phase 2 chuyển sang HRM REST API.                                                                  |
| **Tóm tắt (Summary)**                | Nhân viên gõ câu hỏi → bot gọi LLM 1 lần với conversation history + system prompt (`prompts/policy-bot-system.md`) → LLM trả response bắt đầu bằng đúng 1 tag: `[ANSWER]` (trả thẳng), `[CLARIFY]` (hỏi lại để làm rõ), `[CONFIRM]` (chốt intent trước khi trả lời chi tiết), `[ESCALATE]` (vượt phạm vi). Bot strip tag, hiển thị nội dung cho user. Với `[ESCALATE]` bot prompt confirm Có/Không trước khi tạo ticket. |
| **Mô tả vấn đề (Problem Statement)** | Hiện tại nhân viên hỏi chính sách bằng cách (1) tìm trong file Word/PDF đã share, hoặc (2) hỏi trực tiếp HR qua chat/email. Cách 1 mất thời gian, cách 2 làm HR bị làm phiền với câu hỏi lặp lại. Ước tính (pending HR validate): ~50-80 câu hỏi/tuần toàn bộ NOIS, ~60% lặp lại, HR mất ~3-5 giờ/tuần xử lý Q&A nội bộ.        |

---

## 2. Stakeholders & Actor

### 2.1 Stakeholders

| Vai trò                | Trách nhiệm                                                                                                          |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------- |
| **Primary Actor**      | Nhân viên NOIS — người đặt câu hỏi về policy/HR/guideline                                                            |
| **Secondary Actor(s)** | HR team — nhận ticket trong HRM khi câu hỏi vượt phạm vi tài liệu                                                    |
| **Người phê duyệt**    | CTO + HR Manager — đồng phê duyệt go-live (CTO chốt technical, HR Manager chốt nội dung policy & quy trình escalate) |
| **Đội ngũ phát triển** | Team intern NOIS (Dat Pham Tien et al.) — phát triển bot Teams, tích hợp Anthropic LLM, gửi email HR                  |
| **Quản trị hệ thống**  | IT team NOIS — quản lý Azure Bot Service, manifest Teams, Anthropic proxy credentials, SMTP                          |

### 2.2 Hệ thống / Công cụ tương tác

| Công cụ / Hệ thống      | Mục đích                                                                | Input / Output                                                                                              |
| ----------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| **MS Teams**            | Giao diện chat của nhân viên                                            | Input: tin nhắn user. Output: phản hồi bot (clarification prompt / final answer / escalation prompt)        |
| **Azure Bot Service**   | Routing tin nhắn giữa Teams và backend bot                              | Input: activity từ Teams. Output: gọi `/api/messages`                                                       |
| **Anthropic LLM**       | Claude Sonnet 4.6 qua proxy. System prompt từ `prompts/policy-bot-system.md` chỉ thị LLM phải bắt đầu mỗi response bằng đúng 1 tag (`[ANSWER]`/`[CLARIFY]`/`[CONFIRM]`/`[ESCALATE]`) | Input: full conversation history + system prompt. Output: text reply có tag ở đầu                            |
| **HRM (`hrm.nois.vn`)** | Nhận ticket khi escalate                                                | Input: ticket payload JSON. Output: `{ ticketId, ticketUrl, status }` (assumed schema, pending HRM confirm) |
| **Email (Phase 2)**     | Backup channel — gửi tới `hr@nois.vn`                                   | Output: HTML email                                                                                          |

---

## 3. Pain Points

### Pain Point 1: Nhân viên mất thời gian tự tra cứu chính sách

- **Mô tả:** Tài liệu policy NOIS hiện ở dạng file (Word/PDF) phân tán trong các thư mục share. Nhân viên muốn hỏi 1 câu phải mở nhiều file, search keyword thủ công.
- **Tác động:** Giảm năng suất, nhân viên ngại tra cứu → làm sai policy.
- **Tần suất:** Ước tính 2-3 câu hỏi / nhân viên / tháng (pending HR validate baseline)
- **Chi phí (ước tính):** 5-15 phút / lần tra cứu thủ công
- **Người bị ảnh hưởng:** Toàn bộ nhân viên NOIS

### Pain Point 2: HR bị làm phiền với câu hỏi lặp lại

- **Mô tả:** Nhân viên thường ping HR qua Teams/email để hỏi các câu cơ bản đã có trong tài liệu (giờ làm, ngày nghỉ, quy trình xin phép...).
- **Tác động:** HR mất thời gian trả lời câu hỏi đã được trả lời nhiều lần, không tập trung được vào công việc chuyên sâu.
- **Tần suất:** Ước tính ~50-80 câu hỏi/tuần toàn NOIS (pending HR validate)
- **Chi phí (ước tính):** ~3-5 giờ HR/tuần dành cho Q&A nội bộ
- **Người bị ảnh hưởng:** HR team (1 HR Manager + 2 Recruiter + 1 C&B Admin tại thời điểm hiện tại)

### Pain Point 3: Không có audit trail cho các câu hỏi vượt phạm vi

- **Mô tả:** Khi câu hỏi nhân viên vượt phạm vi tài liệu, hiện không có cơ chế ghi lại để (1) HR xử lý theo quy trình chính thức, (2) data team biết câu hỏi nào nên bổ sung vào tài liệu.
- **Tác động:** Câu hỏi quan trọng có thể bị bỏ sót hoặc xử lý không đồng nhất giữa các HR khác nhau.
- **Tần suất:** Ước tính ~15-20% câu hỏi vượt phạm vi (pending baseline đo trong 1 tháng đầu)
- **Chi phí (ước tính):** Câu hỏi không được tracking → kiến thức mới không được bổ sung vào KB
- **Người bị ảnh hưởng:** HR team, nhân viên có câu hỏi đặc thù

### Pain Point 4: Nhân viên đặt câu hỏi mơ hồ → câu trả lời không trúng ý

- **Mô tả:** Nhân viên thường gõ câu hỏi ngắn / mơ hồ (vd: "Nghỉ phép?", "Bảo hiểm?") khiến bot phải đoán intent → câu trả lời có thể không đúng cái user thật sự muốn biết.
- **Tác động:** User phải hỏi lại nhiều lần, hoặc tệ hơn — áp dụng sai policy mà không biết.
- **Tần suất:** Ước tính ~30-40% câu hỏi cần clarify (pending đo trong Phase 1)
- **Chi phí (ước tính):** Mỗi lần hỏi lại tốn 1-2 lượt thêm
- **Người bị ảnh hưởng:** Nhân viên (lấy thông tin sai), HR (phải sửa hiểu nhầm sau này)

---

## 4. Workflow

### 4.1 As-Is (Hiện trạng)

**Mô tả tổng quan:** Nhân viên có câu hỏi → mở file policy hoặc ping HR → HR đọc câu hỏi và trả lời thủ công → câu hỏi không được lưu tập trung.

**Preconditions:** Nhân viên có quyền truy cập thư mục share chứa tài liệu policy, và/hoặc có liên hệ HR qua Teams/email.

**Trigger:** Nhân viên cần biết một thông tin về policy/quy trình.

| Bước | Tên bước                          | Actor         | Công cụ              | Mô tả chi tiết                                                                               | Thời gian      |
| ---- | --------------------------------- | ------------- | -------------------- | -------------------------------------------------------------------------------------------- | -------------- |
| 1    | Tìm trong tài liệu                | Nhân viên     | Word/PDF, OneDrive   | Mở file policy, Ctrl+F tìm keyword                                                           | 5-15 phút      |
| 2a   | Tìm thấy → đọc và áp dụng         | Nhân viên     | Word/PDF             | Đọc đoạn tài liệu, hiểu, áp dụng                                                             | 2-5 phút       |
| 2b   | Không tìm thấy → hỏi HR           | Nhân viên     | Teams/Email          | Gửi tin nhắn / email cho HR                                                                  | 1-2 phút       |
| 3    | HR đọc câu hỏi và trả lời         | HR            | Teams/Email          | HR phải tạm dừng việc đang làm, đọc, trả lời                                                 | 5-15 phút      |
| 4    | Nhân viên nhận trả lời            | Nhân viên     | Teams/Email          | Có thể có follow-up question                                                                 | 0-5 phút       |

**Alternative / Exception:** Nếu HR không online → nhân viên chờ tới khi HR rep, có thể vài giờ.

**Postconditions:** Nhân viên có câu trả lời. Câu hỏi không được ghi lại tập trung.

**Nỗ lực As-Is:**
- Mỗi câu hỏi tự tra cứu: 5-15 phút (estimate)
- Mỗi câu hỏi qua HR: 5-30 phút (estimate, gồm thời gian chờ HR)
- HR mỗi tuần dành cho Q&A nội bộ: ~3-5 giờ (estimate, pending HR validate)

---

### 4.2 To-Be (Khi áp dụng PolicyBot — LLM-driven smart triage)

**Mô tả tổng quan:** Nhân viên chat trực tiếp với PolicyBot trong Teams. Mỗi turn, bot gọi LLM **đúng 1 lần** với full conversation history + system prompt. LLM tự quyết định cách phản hồi qua 1 trong 4 tag:
- `[ANSWER]` — câu hỏi đơn giản/rõ ràng → trả lời thẳng (chiếm đa số)
- `[CLARIFY]` — câu hỏi mơ hồ → hỏi lại để làm rõ
- `[CONFIRM]` — sau nhiều clarify hoặc câu hỏi phức tạp → chốt intent trước khi trả lời chi tiết
- `[ESCALATE]` — vượt phạm vi tài liệu hoặc dữ liệu cá nhân → đề xuất tạo ticket HR

Bot parse tag, strip khỏi text, hiển thị body. Câu hỏi đơn giản (vd: "Hi", "1 năm được nghỉ phép mấy ngày?") → trả lời ngay không cần clarify, giảm friction cho user.

**Preconditions:**
- Nhân viên có account NOIS, đã được add vào team/chat chứa PolicyBot
- Anthropic credentials hợp lệ (`ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`)
- File system prompt tồn tại tại `prompts/policy-bot-system.md`
- (Phase 2) HRM đã cấp endpoint API + credential cho bot

**Trigger:** Nhân viên gửi tin nhắn cho PolicyBot trong Teams.

| Bước | Tên bước                                | Actor                  | Công cụ                  | Mô tả chi tiết                                                                                                                                                | Thời gian      |
| ---- | --------------------------------------- | ---------------------- | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| 1    | User gõ câu hỏi                          | Nhân viên              | MS Teams                 | Câu hỏi tự nhiên, tiếng Việt                                                                                                                                  | < 5 giây       |
| 2    | Bot pre-check BR-13 (personal data)     | Hệ thống               | `personalDataDetector`   | Nếu match keyword cá nhân (`của tôi` + `lương/phép/BHXH/...`) → bypass LLM, đề xuất escalate ngay                                                              | < 50 ms        |
| 3    | Bot gọi LLM 1 lần                       | Hệ thống               | Anthropic SDK            | Gửi `messages` (full history) + `system` (load từ `prompts/policy-bot-system.md`, cached). LLM trả response bắt đầu bằng đúng 1 tag                            | 2-8 giây       |
| 4    | Bot parse tag + route                   | Hệ thống               | `parseLlmReply()`        | Match pattern `^\[(ANSWER\|CLARIFY\|CONFIRM\|ESCALATE)\]` → tách action + body. Không tag → default `ANSWER`                                                   | < 1 ms         |
| 5a   | Tag `[ANSWER]`                          | Hệ thống               | MS Teams                 | Hiển thị body thẳng cho user. Kết thúc turn.                                                                                                                  | < 1 giây       |
| 5b   | Tag `[CLARIFY]`                         | Hệ thống               | MS Teams                 | Hiển thị câu hỏi clarify cho user. Bot không cần lưu pending state — turn tiếp theo, LLM thấy chính `[CLARIFY]` của mình trong history và tự quyết bước kế.   | < 1 giây       |
| 5c   | Tag `[CONFIRM]`                         | Hệ thống               | MS Teams                 | Hiển thị summary intent + "Có/Không". Tương tự CLARIFY — bot không cần state riêng, LLM tự xử user response qua history.                                       | < 1 giây       |
| 5d   | Tag `[ESCALATE]`                        | Hệ thống               | MS Teams                 | Set `pendingEscalation` state (TTL 5 phút). Append "Bạn có muốn gửi yêu cầu cho HR không? (**Có** / **Không**)"                                                | < 1 giây       |
| 6    | Multi-turn                              | Nhân viên              | MS Teams                 | User hỏi tiếp → quay lại bước 2. LLM thấy toàn bộ history nên giữ context tự nhiên.                                                                            | -              |

**Alternative Flow A — Escalation flow (sau tag `[ESCALATE]`):**
- A1. Bot set `pendingEscalation` + prompt confirm
- A2. User trả "Có" → bot gửi email/HRM ticket với conversation log + lý do escalate
- A3. User trả "Không" / "Bỏ qua" → bot huỷ pending, suggest gõ `/ticket` sau nếu cần
- A4. User trả text khác → bot drop pending, treat as new message

**Alternative Flow B — Escalation thủ công:**
- B1. User gõ `/ticket` → bot dùng câu hỏi + reply gần nhất tạo ticket
- B2. Nếu có `pendingEscalation` active → gửi ticket với context đó luôn

**Alternative Flow C — Reset hội thoại:**
- C1. User gõ `/reset` → bot xoá conversation log + pendingEscalation

**Alternative Flow D — Direct mode (power user):**
- D1. User gõ `/direct <câu hỏi>` → bot inject hint vào user message yêu cầu LLM trả lời thẳng (skip clarify/confirm)
- D2. LLM thường sẽ trả `[ANSWER]` ngay

**Exception Flows:**
- E-1. LLM call timeout/error → bot trả "Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại sau." + log error
- E-2. LLM trả response không có tag → bot default sang `ANSWER`, hiển thị nguyên text (LLM quên tag → degrade gracefully)
- E-3. HRM/SMTP lỗi khi tạo ticket → bot trả "Không thể gửi yêu cầu lúc này. Vui lòng liên hệ HR trực tiếp."
- E-4. User trả lời mơ hồ trong `pendingEscalation` state (không phải Có/Không) → bot drop pending, treat as new message
- E-5. `pendingEscalation` quá TTL 5 phút → bot tự drop, user gõ tin mới sẽ được xử lý như câu mới

**Postconditions:**
- Conversation log lưu in-memory (TTL 24h, max 100 entry/conversation), bao gồm cả raw LLM response có tag để LLM thấy lịch sử của chính nó ở turn sau
- Nếu escalate: audit log JSONL ghi entry, ticket gửi qua email/HRM

**Nỗ lực To-Be:**
- Câu đơn giản (đa số) → answer trực tiếp: < 8 giây
- Câu phức tạp cần clarify → 2-3 turn, tổng < 30 giây
- Escalation → ticket: < 30 giây
- HR Q&A workload: **mục tiêu giảm 60-70%** xuống ~1-1.5 giờ/tuần (pending HR baseline)

---

### 4.3 So sánh As-Is vs To-Be

| Bước                       | As-Is                                | To-Be                                                                  | Cải tiến                                  |
| -------------------------- | ------------------------------------ | ---------------------------------------------------------------------- | ----------------------------------------- |
| Tra cứu thông tin policy   | Mở file → Ctrl+F → đọc (5-15 phút)   | Chat tự nhiên, đa số trả lời thẳng < 8 giây                            | ~95% thời gian                            |
| Đảm bảo trúng ý            | Không có cơ chế — đoán intent        | LLM tự CLARIFY khi mơ hồ, CONFIRM khi cần chốt — không bắt buộc step thừa | Giảm hiểu nhầm mà không gây friction      |
| Hỏi HR                     | Ping HR, chờ trả lời (5 phút - vài giờ) | Bot trả lời tức thì 24/7                                              | Loại bỏ thời gian chờ                     |
| Câu hỏi vượt phạm vi       | Không có audit trail                 | Ticket gửi qua email/HRM với câu hỏi gốc + history đầy đủ + JSONL log  | Audit trail đầy đủ                        |
| HR workload Q&A nội bộ     | ~3-5 giờ/tuần (estimate)             | ~1-1.5 giờ/tuần (target, pending validate)                             | Giảm ~60-70% câu hỏi lặp lại              |

---

## 5. Thông số đầu vào & Nguồn dữ liệu

### 5.1 Thông số đầu vào

| Thông số                          | Nguồn          | Mô tả                                                                              | Bắt buộc? |
| --------------------------------- | -------------- | ---------------------------------------------------------------------------------- | --------- |
| Câu hỏi của nhân viên             | MS Teams       | Text tự nhiên, tiếng Việt                                                          | Có        |
| Confirmation response (HITL)      | MS Teams       | "Có / Không / Bỏ qua" hoặc text bổ sung clarification                              | Có        |
| Conversation ID (Teams)           | MS Teams       | Định danh phiên chat, dùng để key conversation log + pendingEscalation Map         | Có        |
| Tên nhân viên                     | Teams Activity | Lấy từ `context.activity.from.name`                                                | Có        |
| Lệnh đặc biệt                     | MS Teams       | `/reset`, `/ticket`, `/direct <câu hỏi>` (skip clarification)                      | Không     |

### 5.2 Nguồn dữ liệu cho xử lý

| Dữ liệu                            | Nguồn hệ thống      | Trường / Ghi chú                                                                                            |
| ---------------------------------- | ------------------- | ----------------------------------------------------------------------------------------------------------- |
| Tài liệu policy NOIS               | LLM context window  | Phase 1: nhúng trực tiếp vào system prompt (`prompts/policy-bot-system.md`) hoặc dùng RAG (Phase 2). Danh sách Phase 1: Sổ tay nhân viên, Quy chế lương thưởng, Quy định nghỉ phép, BHYT-BHXH, Quy trình xin phép, Code of Conduct (pending HR confirm phiên bản cuối) |
| Conversation history (cho LLM)     | Bot in-memory       | Toàn bộ lịch sử hội thoại được build thành `ChatTurn[]` (user/assistant) qua `buildLlmHistory()` và gửi vào `messages.create()` của Anthropic SDK. Stateless server-side — context giữ qua client | 
| Conversation log                   | Bot in-memory       | `Map<conversationId, ChatEntry[]>` — TTL 24h, max 100 entry/conversation. Roles: `user`/`bot`/`clarify`/`confirm`/`answer` |
| Pending escalation state           | Bot in-memory       | `Map<conversationId, { userQuestion, botReply, createdAt }>` — TTL 5 phút                                    |
| HRM ticket schema (Phase 2)        | HRM API             | `POST /api/tickets` với body: `{ requester, title, description, category, priority, conversationLog, metadata }` — pending HRM admin confirm exact schema |
| Email ticket (Phase 1)             | SMTP                | `nodemailer` gửi tới `HR_EMAIL` qua `SMTP_HOST:SMTP_PORT` với `SMTP_USER`/`SMTP_PASS` (App Password cho Gmail). Body HTML có conversation log đầy đủ |

---

## 6. Quy trình routing & Tiêu chí đánh giá

> Use case này KHÔNG phải bài toán optimization/ranking. Decision logic giờ nằm bên trong LLM (qua system prompt) thay vì hard-coded keyword matching như v0.2.

### 6.1 Tag-based routing (core decision logic)

> LLM tự quyết định 1 trong 4 hành động qua tag ở đầu response. Bot chỉ parse + route. System prompt (`prompts/policy-bot-system.md`) chứa rules + examples cho mỗi tag.

| Tag           | Khi LLM dùng                                                                                            | Bot xử lý                                                                                 |
| ------------- | ------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `[ANSWER]`    | Câu hỏi đơn giản, factual, đã đủ thông tin (chào hỏi, "1 năm nghỉ phép mấy ngày", "giờ làm việc")        | Strip tag, hiển thị body cho user. Kết thúc turn.                                          |
| `[CLARIFY]`   | Câu hỏi mơ hồ, có nhiều cách hiểu, thiếu thông tin (vd: "Bảo hiểm?" — BHYT/BHXH/thai sản/tai nạn?)        | Strip tag, hiển thị câu clarify. User trả lời → turn sau LLM thấy chính `[CLARIFY]` trước đó của mình + user response trong history → tự quyết bước kế |
| `[CONFIRM]`   | Sau nhiều clarify, hoặc trước khi trả lời câu phức tạp/rủi ro hiểu nhầm cao                              | Strip tag, hiển thị summary intent. User trả "Có" → turn sau LLM tự trả `[ANSWER]` chi tiết |
| `[ESCALATE]`  | Vượt phạm vi tài liệu, câu hỏi về dữ liệu cá nhân của user, câu pháp lý nhạy cảm, cần human judgement   | Set `pendingEscalation`, prompt user confirm Có/Không. Nếu Có → tạo ticket                |

### 6.2 Parser logic

```typescript
const TAG_PATTERN = /^\s*\[(ANSWER|CLARIFY|CONFIRM|ESCALATE)\]\s*/i;

function parseLlmReply(raw: string): { action: LlmAction; body: string } {
  const m = raw.match(TAG_PATTERN);
  if (!m) return { action: 'ANSWER', body: raw.trim() };  // graceful fallback
  return { action: m[1].toUpperCase(), body: raw.slice(m[0].length).trim() };
}
```

- **Default fallback:** Nếu LLM quên tag → treat as `[ANSWER]` (hiển thị nguyên text).
- **Case-insensitive:** `[answer]`, `[Answer]`, `[ANSWER]` đều OK.
- **Leading whitespace tolerated:** `"  \n  [CLARIFY]..."` parse được.

### 6.3 Pre-LLM gate (BR-13 — Personal data hard-block)

> 1 chỉ check kiểu hard-coded còn lại — chạy TRƯỚC khi gọi LLM. Đây là safety net không phụ thuộc LLM judgement.

```typescript
function isPersonalDataQuestion(text: string): boolean {
  // Regex bidirectional: KEYWORD.*POSSESSIVE OR POSSESSIVE.*KEYWORD
  // KEYWORDS: lương, thu nhập, phép, nghỉ phép, BHXH, BHYT, bảo hiểm, hợp đồng
  // POSSESSIVE: của tôi, cua toi, tôi, toi
}
```

Match → bot **không gọi LLM**, đề xuất escalate ngay với lý do "dữ liệu cá nhân".

### 6.4 Tiêu chí bổ sung (đã quyết định cho Phase 1)

| #   | Tiêu chí                                   | Quyết định Phase 1                                                                                   | Áp dụng?      |
| --- | ------------------------------------------ | ---------------------------------------------------------------------------------------------------- | ------------- |
| 1   | **Confidence score từ LLM**                | Anthropic API không expose explicit confidence — dùng LLM judgement qua tag                          | [ ] Phase 2   |
| 2   | **Clarify retry limit cứng**               | BỎ ở v0.3 — LLM tự quyết khi nào dừng clarify (qua history awareness). Không còn hard retry counter | [ ] Bỏ        |
| 3   | **Negative feedback từ user (👍/👎)**      | Thêm reaction collector dưới reply; 👎 → trigger escalate suggestion                                 | [ ] Phase 2   |
| 4   | **Câu hỏi cần dữ liệu cá nhân**            | Pre-LLM regex check (xem §6.3). Bắt buộc escalate, không gọi LLM                                     | [x] Áp dụng   |
| 5   | **Tag missing trong LLM response**         | Default sang `[ANSWER]`, hiển thị nguyên text — degrade gracefully                                   | [x] Áp dụng   |

---

## 7. Business Rules

| #     | Rule                                | Mô tả chi tiết                                                                                                                       | Áp dụng khi                          |
| ----- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------ |
| BR-1  | Single tenant                       | Bot chỉ phục vụ user trong tenant NOIS (tenant ID `5e2a3cbd-...`)                                                                    | Mọi tin nhắn                         |
| BR-2  | Phase 1 dùng email SMTP             | Escalation Phase 1 gửi qua email (`HR_EMAIL` via nodemailer). Phase 2 chuyển sang HRM REST API.                                       | Khi escalate                         |
| BR-3  | Email gửi tới HR_EMAIL              | Biến `HR_EMAIL` cấu hình trong `.env` (mặc định gửi tới mail HR team chung)                                                          | Phase 1                              |
| BR-4  | Multi-turn qua conversation history | Bot giữ context bằng cách gửi full `messages[]` mỗi turn (stateless server-side). User gõ `/reset` để xoá log.                       | Mọi hội thoại                        |
| BR-5  | Conversation log retention          | Log in-memory, TTL 24h, max 100 entry/conversation                                                                                   | Mọi hội thoại                        |
| BR-6  | Confirmation trước khi escalate     | Bot KHÔNG tự tạo ticket — phải hỏi "Có/Không" trước, hoặc user gõ `/ticket`                                                          | Khi LLM trả tag `[ESCALATE]`         |
| BR-7  | Tài liệu chính thức = system prompt | Bot KHÔNG search Internet. Phase 1: tài liệu policy nhúng trong system prompt. Phase 2: RAG. Nếu vượt phạm vi → escalate (không bịa). | Mọi câu hỏi                          |
| BR-8  | Ticket payload đầy đủ context       | Ticket bao gồm: tên user, câu hỏi gốc, reply bot, toàn bộ history hội thoại (formatted)                                              | Khi tạo ticket                       |
| BR-9  | Audit trail                         | Mỗi escalation lưu log JSONL tại `./logs/escalations/YYYY-MM-DD.jsonl` (rotate hàng ngày, retention 90 ngày) — pending HR confirm có cần lưu trong HRM không | Mọi escalation                       |
| BR-10 | PDPA / Privacy                      | Log nội dung chat trong 24h in-memory + 90 ngày trên đĩa cho escalation. Welcome message thông báo user về việc log + cách opt-out qua `/reset`. Pending legal review chính thức trước go-live | Mọi hội thoại                        |
| BR-11 | LLM-driven smart triage             | Bot KHÔNG ép buộc clarification cho mọi câu — LLM quyết định khi nào ANSWER / CLARIFY / CONFIRM / ESCALATE. Câu đơn giản trả lời ngay. | Mọi câu hỏi mới                      |
| BR-12 | LLM tag mandatory                   | System prompt yêu cầu LLM bắt đầu mỗi response bằng đúng 1 trong 4 tag. Nếu LLM quên → default sang ANSWER (degrade gracefully)      | Mọi LLM response                     |
| BR-13 | Câu hỏi dữ liệu cá nhân             | Bot KHÔNG bao giờ truy cập dữ liệu cá nhân của user (lương, phép còn lại...) — pre-LLM regex gate detect → escalate ngay, không gọi LLM | Khi detect personal-data keyword     |

---

## 8. Validation & Constraints

| #    | Rule                            | Mô tả                                                                                  | Xử lý khi vi phạm                                       |
| ---- | ------------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| V-1  | Tin nhắn không rỗng             | Bot bỏ qua tin nhắn rỗng/whitespace                                                    | Không phản hồi                                          |
| V-2  | User trong tenant NOIS          | Single tenant — Azure Bot Service tự reject user ngoài tenant                          | Teams báo lỗi auth                                      |
| V-3  | Anthropic credentials hợp lệ    | `ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN` phải có trong `.env`. Model qua `ANTHROPIC_DEFAULT_SONNET_MODEL` | Bot trả "đang gặp sự cố"                                |
| V-4  | SMTP credentials hợp lệ (Phase 1) | `SMTP_HOST`/`SMTP_PORT`/`SMTP_USER`/`SMTP_PASS`/`HR_EMAIL` phải có trong `.env`        | Bot trả "không thể gửi yêu cầu lúc này"                 |
| V-5  | Confirmation trước escalate     | User phải gõ "Có/yes/ok/đồng ý" để xác nhận escalation                                 | Nếu trả "Không" → huỷ escalation                        |
| V-6  | Lệnh đặc biệt được parse đúng   | `/reset`, `/ticket`, `/direct` (case-insensitive)                                       | Sai lệnh → xử lý như tin nhắn thường                    |
| V-7  | Conversation log size           | Tối đa 100 entry/conversation                                                          | Auto-prune entry cũ nhất                                |
| V-8  | Conversation TTL                | Sau 24h không hoạt động → xoá log                                                       | Sweep mỗi giờ                                           |
| V-9  | XSS trong email body            | Escape mọi user/bot text khi đưa vào HTML email                                        | Đã apply `escapeHtml()` trong `ticketService.ts`        |
| V-10 | XSS / injection trong HRM payload (Phase 2) | HRM body là JSON, escape mọi field user-controlled trước khi `JSON.stringify`. Content-Type: `application/json; charset=utf-8` | Sanitize bằng `escapeForJson()` utility (Phase 2)       |
| V-11 | LLM tag presence                | Parser default về `[ANSWER]` nếu response không có tag — không reject                  | Degrade gracefully, hiển thị nguyên text                |
| V-12 | Pending escalation TTL          | Pending state hết hạn sau 5 phút                                                       | User gõ tin nhắn sau 5 phút → xử lý như câu mới         |
| V-13 | System prompt loaded            | `prompts/policy-bot-system.md` phải đọc được lúc startup. Cached sau lần đầu.          | Nếu fail → log error + dùng prompt rỗng (LLM hoạt động kém nhưng không crash) |

---

## 9. UI/UX

### 9.1 Giao diện

- **Kênh:** MS Teams (personal, team, groupchat scopes — theo manifest)
- **Format tin nhắn:** Plain text + Markdown (bold, list)
- **Welcome message** khi user mới được add: hiển thị mục đích bot + danh sách lệnh hỗ trợ (`/reset`, `/ticket`, `/direct`) + note ngắn về flow + PDPA notice
- **Typing indicator:** bot gửi `typing` activity khi đang chờ LLM trả lời

### 9.2 Trải nghiệm

- **Response time target:**
  - Câu đơn giản (`[ANSWER]` trực tiếp): < 8 giây
  - Câu cần clarify (multi-turn): < 25 giây tổng
- **Hội thoại tự nhiên:** user không cần gõ command đặc biệt cho câu hỏi thông thường
- **Multi-turn:** bot giữ context qua conversation log + gửi full history mỗi turn cho đến khi `/reset` hoặc TTL 24h
- **HITL chỉ khi cần:** câu đơn giản trả lời ngay (không ép clarify). LLM tự quyết khi nào cần CLARIFY/CONFIRM.
- **Confirmation cho escalation:** trước khi tạo ticket bot luôn hỏi "Có / Không"
- **Power-user mode:** `/direct <câu hỏi>` để báo LLM trả lời thẳng

### 9.3 Hiển thị kết quả — Phản hồi Bot

| Tên trường              | Mô tả                                                                                                            | Rule                                                       |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| ANSWER message          | Body sau khi strip tag `[ANSWER]` — text trả lời thẳng                                                            | Khi LLM trả tag `[ANSWER]`                                 |
| CLARIFY message         | Body sau khi strip tag `[CLARIFY]` — câu hỏi lại để làm rõ                                                       | Khi LLM trả tag `[CLARIFY]`                                |
| CONFIRM message         | Body sau khi strip tag `[CONFIRM]` — chốt intent, format "Tôi hiểu... Đúng không? (Có / Không)"                   | Khi LLM trả tag `[CONFIRM]`                                |
| Đề xuất escalation      | Body `[ESCALATE]` + "Bạn có muốn gửi yêu cầu cho HR không? (**Có** / **Không**)"                                  | Khi LLM trả `[ESCALATE]` hoặc BR-13 personal data hit       |
| Xác nhận ticket sent    | "Đã gửi yêu cầu cho HR. Bộ phận HR sẽ liên hệ bạn sớm nhất có thể."                                              | Sau khi email gửi thành công                               |
| Welcome message         | Giới thiệu bot + danh sách lệnh + note ngắn về flow + PDPA notice                                                | Trigger: `onMembersAdded` (user mới)                       |
| Reset confirmation      | "Đã reset cuộc trò chuyện..."                                                                                    | Sau lệnh `/reset`                                          |
| Error message           | "Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại sau."                                                              | Khi LLM API lỗi/timeout                                    |

---

## 10. Dữ liệu đầu vào & đầu ra (chi tiết kỹ thuật)

### 10.1 Input

| Nguồn         | Trường                | Kiểu dữ liệu | Đơn vị | Ghi chú                                  |
| ------------- | --------------------- | ------------ | ------ | ---------------------------------------- |
| Teams         | `activity.text`       | String       |        | Câu hỏi của user (UTF-8)                 |
| Teams         | `conversation.id`     | String       |        | Định danh hội thoại                      |
| Teams         | `from.name`           | String       |        | Tên hiển thị của user                    |
| Teams         | `from.id`             | String       |        | AAD object ID của user                   |
| `.env`        | `MicrosoftAppId`      | UUID         |        | Bot Framework App ID                     |
| `.env`        | `MicrosoftAppPassword`| String       |        | Bot Framework client secret              |
| `.env`        | `ANTHROPIC_BASE_URL`  | URL          |        | Proxy/gateway của Anthropic API          |
| `.env`        | `ANTHROPIC_AUTH_TOKEN`| String       |        | Auth token cho proxy                     |
| `.env`        | `ANTHROPIC_DEFAULT_SONNET_MODEL` | String |     | Model ID (vd: `claude-sonnet-4-6`)       |
| `.env`        | `AIQ_TIMEOUT_MS`      | Number       | ms     | Timeout cho LLM call (default 30000)     |
| `.env`        | `LLM_MAX_TOKENS`      | Number       | tokens | Max output tokens (default 4096)         |
| `.env`        | `POLICY_BOT_SYSTEM_PROMPT_FILE` | Path |        | Override path tới system prompt (default `prompts/policy-bot-system.md`) |
| `.env`        | `SMTP_HOST`           | String       |        | SMTP server (vd: `smtp.gmail.com`)       |
| `.env`        | `SMTP_PORT`           | Number       |        | 587 (STARTTLS) hoặc 465 (SSL)            |
| `.env`        | `SMTP_USER`           | String       |        | Email user                               |
| `.env`        | `SMTP_PASS`           | String       |        | App password (cho Gmail) hoặc password   |
| `.env`        | `HR_EMAIL`            | Email        |        | Email HR nhận ticket                     |
| `.env`        | `AUDIT_LOG_DIR`       | Path         |        | Thư mục JSONL audit logs                 |
| `.env` (Phase 2) | `HRM_BASE_URL`     | URL          |        | `https://hrm.nois.vn` (Phase 2)          |
| `.env` (Phase 2) | `HRM_API_KEY`      | String       |        | API key HRM (Phase 2)                    |

### 10.2 Output

| Loại                          | Trường                                                                                                                                                                            | Mô tả                                            |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| Tin nhắn Teams (answer)       | `text` = body sau khi strip tag `[ANSWER]`                                                                                                                                        | Câu trả lời từ LLM                              |
| Tin nhắn Teams (clarify)      | `text` = body sau khi strip tag `[CLARIFY]`                                                                                                                                       | Câu hỏi clarify từ LLM                          |
| Tin nhắn Teams (confirm)      | `text` = body sau khi strip tag `[CONFIRM]`                                                                                                                                       | Câu confirm intent từ LLM                       |
| Tin nhắn Teams (escalation)   | `text` = body `[ESCALATE]` + prompt "Bạn có muốn gửi yêu cầu cho HR không? (Có / Không)"                                                                                          | Khi LLM trả tag ESCALATE hoặc BR-13 hit         |
| Email ticket (Phase 1)        | HTML email gồm: tên user, câu hỏi gốc, bot reply, full conversation log (escaped). Subject: `[PolicyBot Ticket] Yêu cầu hỗ trợ từ <name> — <timestamp>`                            | Gửi tới `HR_EMAIL`                              |
| HRM Ticket payload (Phase 2)  | `{ requester: { name, email }, title: "Câu hỏi policy: ...", description: "<question>\n\n<bot reply>\n\n<full log>", category: HRM_CATEGORY_ID, priority: "medium" }`              | Pending HRM admin confirm exact field names      |
| Audit log file (JSONL)        | `{ timestamp, conversationId, userName, originalQuestion, clarifiedIntent, finalAnswer, escalated, ticketId? }`                                                                   | `./logs/escalations/YYYY-MM-DD.jsonl`            |
| Console log                   | `[Ticket] Đã gửi ticket cho HR: <userName>` / `[bot] LLM error: ...`                                                                                                              | Audit + debugging                                |

---

## 11. Requirements

### 11.1 Functional Requirements

| ID    | Mô tả                                                                                                                | Ưu tiên     |
| ----- | -------------------------------------------------------------------------------------------------------------------- | ----------- |
| FR-1  | Bot nhận tin nhắn từ MS Teams qua endpoint `/api/messages`                                                            | Must        |
| FR-2  | Bot gọi Anthropic LLM 1 lần/turn với full conversation history + system prompt                                         | Must        |
| FR-3  | Bot parse tag `[ANSWER]/[CLARIFY]/[CONFIRM]/[ESCALATE]` ở đầu LLM response và route                                    | Must        |
| FR-4  | Bot default sang `[ANSWER]` nếu LLM quên tag (graceful degradation)                                                    | Must        |
| FR-5  | Bot giữ multi-turn context qua `messages[]` stateless (full history mỗi call)                                          | Must        |
| FR-6  | Bot hiển thị reply qua `continueConversation` (async pattern)                                                          | Must        |
| FR-7  | Bot phát hiện escalation qua tag `[ESCALATE]` (không còn keyword matching)                                              | Must        |
| FR-8  | Bot hỏi user xác nhận trước khi tạo ticket (Có/Không)                                                                 | Must        |
| FR-9  | Bot gửi ticket qua email SMTP (Phase 1) / HRM API (Phase 2) khi user xác nhận hoặc gõ `/ticket`                         | Must        |
| FR-10 | Bot hỗ trợ lệnh `/reset` để xoá conversation log + pending state                                                       | Must        |
| FR-11 | Bot hỗ trợ lệnh `/direct <câu hỏi>` — inject hint yêu cầu LLM trả lời thẳng                                            | Should      |
| FR-12 | Bot lưu conversation log in-memory với TTL 24h, max 100 entry                                                          | Must        |
| FR-13 | Bot welcome message khi user mới được add (kèm giải thích flow + PDPA notice)                                          | Must        |
| FR-14 | Bot detect câu hỏi cần dữ liệu cá nhân (pre-LLM regex) → bắt buộc escalate, không gọi LLM                              | Must        |
| FR-15 | Bot load system prompt từ `prompts/policy-bot-system.md` lúc startup, cached                                            | Must        |
| FR-16 | Bot escape XSS/injection trong nội dung gửi qua email                                                                  | Must        |
| FR-17 | Bot hiển thị typing indicator khi đang chờ LLM                                                                          | Should      |
| FR-18 | Bot graceful error message khi LLM/SMTP lỗi                                                                             | Must        |
| FR-19 | Bot ghi audit log JSONL cho mọi escalation                                                                              | Must        |
| FR-20 | Bot serialize message handling per-conversation (lock) để tránh race condition                                          | Must        |
| FR-21 | Bot expose CLI tester (`npm run cli`) để smoke-test flow local                                                          | Could       |

### 11.2 Non-Functional Requirements

| ID    | Category        | Mô tả                                                                                    | Target                                                       |
| ----- | --------------- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| NFR-1 | Performance     | Thời gian LLM response (1 call)                                                          | < 8 giây cho 95% requests                                    |
| NFR-2 | Performance     | Tổng thời gian end-to-end (input → bot reply)                                             | < 10 giây cho câu đơn giản, < 25 giây cho câu cần clarify    |
| NFR-3 | Performance     | Thời gian gửi email ticket                                                                | < 5 giây                                                     |
| NFR-4 | Usability       | Câu trả lời tiếng Việt, ngữ pháp tự nhiên                                                | Sample 20 câu hỏi test, HR đánh giá ≥ 4/5 trước go-live      |
| NFR-5 | Usability       | Tỷ lệ LLM trả `[ANSWER]` trực tiếp cho câu đơn giản (giảm friction)                       | ≥ 60% (target — tracked qua log analysis)                    |
| NFR-6 | Reliability     | Uptime bot                                                                                | > 99% (giờ làm việc T2-T6, 8h-18h)                           |
| NFR-7 | Security        | Auth qua Azure AD single tenant                                                          | Bắt buộc                                                     |
| NFR-8 | Security        | API key/secret lưu trong env, không commit                                               | Bắt buộc                                                     |
| NFR-9 | Scalability     | Số user đồng thời                                                                        | ~50 user đồng thời (toàn NOIS staff hiện tại, headroom 2x)   |
| NFR-10| Maintainability | Tách module rõ ràng (`bot.ts`, `aiqClient.ts`, `ticketService.ts`, `conversationLog.ts`, `personalDataDetector.ts`, `auditLog.ts`) + system prompt tách file | Code review pass                                             |
| NFR-11| Observability   | Log lỗi LLM/SMTP ra console + JSONL escalation log + (Phase 2) Azure Application Insights | Phase 1: console + JSONL. Phase 2: App Insights              |
| NFR-12| Testability     | Unit + integration tests cho parser, history builder, normalize confirm                  | Vitest, ≥ 80% coverage cho pure helpers                      |

---

## 12. Xử lý lỗi & Ngoại lệ

| #    | Tình huống                          | Mô tả                                                                                | Cách xử lý                                                                                  |
| ---- | ----------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| E-1  | LLM API timeout                     | Anthropic không trả lời trong `AIQ_TIMEOUT_MS` (default 30s)                         | Bot trả "Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại sau." + log error                    |
| E-2  | LLM API error (4xx/5xx/403)         | Proxy reject, credentials sai, rate limit                                            | Bot trả "Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại sau." + log full error               |
| E-3  | LLM response không có tag           | LLM quên prefix tag                                                                  | V-11 — default sang `[ANSWER]`, hiển thị nguyên text                                        |
| E-4  | System prompt file không đọc được   | `prompts/policy-bot-system.md` thiếu hoặc không có quyền đọc                         | Log error + dùng prompt rỗng (LLM hoạt động kém hơn nhưng không crash)                      |
| E-5  | SMTP lỗi khi gửi email              | Auth fail, host unreachable, password sai                                             | Bot trả "Không thể gửi yêu cầu lúc này. Vui lòng liên hệ HR trực tiếp." + log error          |
| E-6  | User trả lời mơ hồ ở escalate step  | User reply trong `pendingEscalation` với text khác Có/Không/Bỏ qua                   | Default: drop pending, treat as new message → đẩy vào LLM call                              |
| E-7  | Bot Service auth fail               | App ID/Secret sai, tenant không khớp                                                 | Teams hiển thị lỗi "Bot is not available" — IT cần check `.env`                             |
| E-8  | Conversation log overflow           | > 100 entry                                                                          | Auto-prune entry cũ nhất                                                                    |
| E-9  | Memory leak (instance restart)      | Bot restart → mất conversation log + `pendingEscalation`                              | Acceptable trong Phase 1 (in-memory). Phase 2: Redis/Azure Table.                           |
| E-10 | Personal data hỏi qua bypass        | User cố lách regex (vd: viết sai chính tả) → câu lọt vào LLM                         | LLM được train qua system prompt để tự `[ESCALATE]` cho câu dữ liệu cá nhân — defense-in-depth |
| E-11 | Concurrent messages same conv       | User gửi nhiều tin liên tiếp khi bot đang xử lý turn trước                            | `withConversationLock()` serialize handling per conversation — tránh race condition         |
| E-12 | Pending escalation TTL expired      | User để 5+ phút rồi gõ tin → state cũ                                                | TTL gate drop pending tự động, tin mới xử lý như câu mới                                    |

---

## 13. Test Cases

| TC ID  | Category              | Mô tả                                                                       | Điều kiện                                            | Kết quả mong đợi                                                  |
| ------ | --------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------- |
| TC-01  | Tag ANSWER simple     | LLM trả `[ANSWER]Chào bạn!...` cho câu "Hi"                                 | Câu hỏi đơn giản                                     | Bot strip tag, hiển thị body, kết thúc turn                       |
| TC-02  | Tag ANSWER factual    | LLM trả `[ANSWER]Theo quy định...` cho "1 năm nghỉ phép mấy ngày?"          | Câu factual rõ ràng                                  | Bot trả lời thẳng, không clarify                                   |
| TC-03  | Tag CLARIFY           | LLM trả `[CLARIFY]Bạn hỏi về BHYT hay BHXH?` cho "Bảo hiểm?"                | Câu hỏi mơ hồ                                        | Bot hiển thị câu clarify. Turn sau LLM thấy lịch sử + tự quyết tiếp |
| TC-04  | Tag CONFIRM           | Sau nhiều clarify, LLM trả `[CONFIRM]Tôi hiểu bạn hỏi về X. Đúng không?`   | Câu phức tạp đã clarify                              | Bot hiển thị confirm prompt                                        |
| TC-05  | Tag ESCALATE          | LLM trả `[ESCALATE]Câu hỏi vượt phạm vi tài liệu...`                        | Câu vượt phạm vi                                     | Bot set `pendingEscalation` + prompt Có/Không                      |
| TC-06  | Tag missing           | LLM trả raw text không tag                                                  | Parser fallback                                      | Bot default `[ANSWER]`, hiển thị nguyên text                       |
| TC-07  | Case-insensitive tag  | LLM trả `[answer]...`, `[Clarify]...`, `[ESCALATE]...`                       | Parser robustness                                    | Parser nhận đúng tag, tất cả case                                  |
| TC-08  | Multi-turn history    | User hỏi 3 câu liên tiếp, LLM cần thấy lịch sử                              | Bot gửi full `messages[]` mỗi call                   | LLM trả lời câu 3 với context câu 1+2                              |
| TC-09  | `/direct` command     | User gõ `/direct Quy định nghỉ phép?`                                       | Power user                                           | Bot inject hint, LLM thường trả `[ANSWER]` ngay                    |
| TC-10  | Escalation yes        | User trả "Có" sau khi bot đề xuất escalate                                   | TC-05 + reply "Có"                                   | Bot gửi email ticket, trả "Đã gửi yêu cầu..."                      |
| TC-11  | Escalation no         | User trả "Không"                                                             | TC-05 + reply "Không"                                | Bot huỷ pending, trả "OK, nếu cần hỗ trợ..."                       |
| TC-12  | Manual `/ticket`      | User gõ `/ticket` sau câu hỏi                                                | Có pending escalation                                | Bot gửi ticket                                                     |
| TC-13  | `/ticket` empty       | User gõ `/ticket` mà không có pending                                        | Không có pending                                     | Bot hướng dẫn "Bạn muốn gửi yêu cầu gì..."                         |
| TC-14  | Reset                 | User gõ `/reset`                                                             | Có log + pending state                               | Bot xoá log, pending, trả "Đã reset..."                            |
| TC-15  | Welcome               | User mới được add vào team                                                   | `onMembersAdded`                                     | Bot gửi welcome message với PDPA notice                            |
| TC-16  | Personal data         | User hỏi "Tôi còn bao nhiêu ngày phép?"                                      | BR-13 pre-LLM regex detect                           | Bot KHÔNG gọi LLM, đề xuất escalate ngay                           |
| TC-17  | LLM timeout           | Anthropic không trả lời trong 30s                                            | Mock timeout                                         | Bot trả error message graceful                                     |
| TC-18  | LLM 403 error         | Proxy reject với 403                                                         | Mock 403                                             | Bot log error, trả "đang gặp sự cố"                                |
| TC-19  | SMTP down             | nodemailer fail                                                              | Mock SMTP error                                      | Bot trả "Không thể gửi yêu cầu lúc này."                           |
| TC-20  | XSS escape (email)    | Câu hỏi chứa `<script>`, `"`, backslash                                      | Trigger escalation                                   | HTML email được escape, không inject                               |
| TC-21  | Memory cap            | Add > 100 entry vào conversation log                                         | Add 105 entries                                      | Log giữ 100 entries cuối, drop 5 entries đầu                       |
| TC-22  | Memory TTL            | Conversation không hoạt động > 24h                                           | Wait 24h + 1 phút                                    | Sweep job xoá log conversation đó                                  |
| TC-23  | Pending escalation TTL | User để pending > 5 phút rồi gõ tin mới                                     | Wait 5 phút + 30s                                    | Bot drop pending, treat as new message (V-12)                      |
| TC-24  | Concurrency lock      | User gửi 3 tin liên tiếp nhanh                                               | `withConversationLock`                               | Bot xử lý serial, không race condition                             |
| TC-25  | Audit log integrity   | Verify JSONL có đủ field cho mọi escalation                                  | Trigger 10 escalation                                | 10 dòng JSONL tại `./logs/escalations/...`, không thiếu field      |
| TC-26  | System prompt cache   | Restart bot, prompt được load lại                                            | Read prompt 100 lần                                  | Chỉ 1 file read thực sự, các lần sau hit cache                     |

---

## 14. Nỗ lực & KPIs

### 14.1 So sánh nỗ lực

| Mục                                       | As-Is                            | To-Be              | Giảm                              |
| ----------------------------------------- | -------------------------------- | ------------------ | --------------------------------- |
| Thời gian nhân viên tra cứu policy        | 5-15 phút (tự tìm)               | < 10 giây cho câu đơn giản, < 25 giây nếu cần clarify | ~95% |
| Thời gian chờ HR trả lời câu hỏi đơn giản | 5 phút - vài giờ                 | < 10 giây          | Loại bỏ                           |
| HR workload Q&A nội bộ                    | ~3-5 giờ/tuần (estimate)         | ~1-1.5 giờ/tuần (target) | ~60-70%                          |
| Tỷ lệ hiểu nhầm câu hỏi → answer sai      | Chưa đo (estimate ~30-40%)       | < 15% (target — LLM clarify khi cần) | Nhờ LLM-driven triage    |
| Audit trail cho câu hỏi vượt phạm vi      | Không có                         | 100% trong JSONL local + email HR | Mới                       |

### 14.2 KPIs đo lường

| KPI                              | Mô tả                                                                | Target                              |
| -------------------------------- | -------------------------------------------------------------------- | ----------------------------------- |
| Daily active users               | Số user chat với bot/ngày                                            | Baseline tháng 1 = 10-15 user/ngày  |
| Response time (p95)              | Thời gian từ user gửi đến bot reply                                  | < 10 giây cho ANSWER, < 25 giây overall |
| `[ANSWER]` rate                  | % LLM trả `[ANSWER]` trực tiếp (không clarify)                       | ≥ 60% (đo qua log analysis)         |
| `[CLARIFY]` → resolved rate      | % case sau CLARIFY user trả lời và LLM trả `[ANSWER]` ở turn kế      | ≥ 80%                               |
| Escalation rate                  | % câu hỏi LLM trả `[ESCALATE]` hoặc match BR-13                      | < 20% (baseline 1 tháng đầu)        |
| HR ticket processing time        | Thời gian HR xử lý ticket sau khi nhận email                         | < 1 ngày làm việc cho 80% tickets   |
| User satisfaction                | Survey hàng tháng — 1 câu "Bot có hữu ích không?" 1-5                | ≥ 4/5 trung bình                    |
| Câu hỏi lặp lại được giải quyết  | % câu hỏi lặp lại không cần HR can thiệp                             | > 80%                               |

### 14.3 Success Criteria

- Bot deploy thành công vào tenant NOIS, sideload manifest trong Teams hoạt động
- Nhân viên hỏi câu cơ bản → nhận trả lời trực tiếp (`[ANSWER]`) < 10 giây
- Tỷ lệ `[ANSWER]` ≥ 60% cho câu hỏi đơn giản trong tháng đầu (đo qua log)
- Câu hỏi vượt phạm vi → email ticket gửi tới HR với context đầy đủ
- HR confirm chất lượng câu trả lời LLM ≥ 4/5 trên 20 câu hỏi sample trước go-live
- Giảm số câu hỏi nhân viên ping HR trực tiếp ≥ 60% sau 3 tháng (compared baseline tháng 0)

---

## 15. Phụ lục

### 15.1 Glossary

| Thuật ngữ           | Định nghĩa                                                                                         |
| ------------------- | -------------------------------------------------------------------------------------------------- |
| PolicyBot           | Tên bot Teams trong project này                                                                    |
| Anthropic LLM       | Claude Sonnet 4.6 qua proxy `ANTHROPIC_BASE_URL` (custom gateway, không phải `api.anthropic.com` trực tiếp) |
| HRM                 | Hệ thống quản lý HR nội bộ NOIS, host tại `hrm.nois.vn` — Phase 2                                  |
| Conversation history | Toàn bộ lịch sử user/assistant gửi vào `messages[]` của Anthropic API mỗi turn (stateless)        |
| Tag                 | Marker LLM đặt ở đầu response: `[ANSWER]/[CLARIFY]/[CONFIRM]/[ESCALATE]` — định nghĩa hành động bot |
| HITL                | Human-In-The-Loop — user confirm trước khi bot proceed (chỉ khi LLM trả `[CONFIRM]` hoặc `[CLARIFY]`) |
| Escalation          | Hành động bot tạo ticket khi LLM trả `[ESCALATE]` hoặc BR-13 personal data hit                     |
| `/reset`            | Lệnh user gõ để bắt đầu hội thoại mới (xoá log + pending)                                          |
| `/ticket`           | Lệnh user gõ để tạo ticket thủ công                                                                |
| `/direct`           | Lệnh user gõ để inject hint yêu cầu LLM trả lời thẳng (skip clarify/confirm)                       |
| Single tenant       | Bot chỉ phục vụ 1 Azure AD tenant (NOIS)                                                           |
| Pending escalation  | Trạng thái bot đang chờ user confirm gửi ticket sau tag `[ESCALATE]`, TTL 5 phút                  |
| System prompt       | File `prompts/policy-bot-system.md` chứa instructions + examples cho LLM, load cached lúc startup |

### 15.2 Related Use Cases

- UC-SOP-01: SOP Reading — Hỗ trợ sửa máy tính (cùng nhánh "AI hỗ trợ nhân viên nội bộ", có thể reuse clarification pattern)
- UC-RC-01, UC-RC-02: Recruitment Agent (cùng nhánh "AI cho HR")

### 15.3 Tài liệu tham chiếu

- Source code: [`teams-bot/`](../../)
- System prompt: [`prompts/policy-bot-system.md`](../../prompts/policy-bot-system.md)
- Bot Framework docs: https://learn.microsoft.com/en-us/azure/bot-service/
- Anthropic SDK docs: https://docs.anthropic.com/en/api/getting-started
- Anthropic Messages API: https://docs.anthropic.com/en/api/messages
- HRM API docs (Phase 2): pending HRM admin cung cấp — giả định REST JSON tại `https://hrm.nois.vn/api/tickets`

### 15.4 Ví dụ minh hoạ chi tiết (LLM-driven flow)

**Scenario 1 — Câu chào đơn giản (`[ANSWER]` ngay):**

```
User: "Hi"
LLM response: "[ANSWER]Chào bạn! Tôi là PolicyBot, trợ lý tra cứu chính sách công ty NOIS. Bạn cần hỗ trợ gì hôm nay?"
Bot strip tag → hiển thị: "Chào bạn! Tôi là PolicyBot..."
```

- Postcondition: 1 LLM call duy nhất, < 5 giây

---

**Scenario 2 — Câu factual rõ ràng (`[ANSWER]` ngay):**

```
User: "1 năm được nghỉ phép mấy ngày?"
LLM response: "[ANSWER]Theo quy định, nhân viên chính thức được:
- 12 ngày phép/năm với thâm niên dưới 5 năm
- 14 ngày phép/năm với thâm niên 5-10 năm
- 16 ngày phép/năm với thâm niên trên 10 năm

Phép được cộng dần theo tháng (1 ngày/tháng). Bạn có cần biết thêm về cách xin nghỉ không?"
Bot strip tag → hiển thị nguyên body
```

- Postcondition: 1 LLM call, không cần clarify, đáp ứng < 8 giây

---

**Scenario 3 — Câu mơ hồ (`[CLARIFY]` → multi-turn → `[CONFIRM]` → `[ANSWER]`):**

```
Turn 1:
User: "Bảo hiểm?"
LLM response: "[CLARIFY]Bạn đang hỏi về loại bảo hiểm nào ạ?
- BHYT (bảo hiểm y tế)
- BHXH (bảo hiểm xã hội — hưu trí, ốm đau, thai sản)
- Bảo hiểm tai nạn lao động
- Bảo hiểm sức khỏe bổ sung của công ty"
Bot hiển thị câu clarify (không cần set state)

Turn 2:
User: "À, BHXH"
[LLM thấy history: user "Bảo hiểm?" + assistant "[CLARIFY]..." + user "À, BHXH"]
LLM response: "[CLARIFY]Bạn muốn biết cụ thể về phần nào của BHXH ạ? Mức đóng, chế độ hưởng, hay quy trình thủ tục?"

Turn 3:
User: "Thai sản"
LLM response: "[CONFIRM]Tôi hiểu bạn đang hỏi về **chế độ bảo hiểm thai sản trong BHXH** — bao gồm thời gian nghỉ, mức hưởng và thủ tục. Tôi hiểu đúng không ạ? (Có / Không)"

Turn 4:
User: "Có"
LLM response: "[ANSWER]Theo quy định BHXH, chế độ thai sản gồm... [chi tiết]"
```

- Postcondition: 4 turn LLM call, mỗi call thấy full history, không cần bot state pending

---

**Scenario 4 — Vượt phạm vi (`[ESCALATE]` → email ticket):**

```
User: "Tôi muốn xin work-from-home dài hạn từ Đà Lạt được không?"
LLM response: "[ESCALATE]Câu hỏi về chính sách work-from-home dài hạn từ địa phương khác hiện chưa có trong tài liệu của tôi. Bạn cần HR xem xét và quyết định trực tiếp."

Bot parse [ESCALATE] → set pendingEscalation + hiển thị:
"Câu hỏi về chính sách work-from-home dài hạn từ địa phương khác hiện chưa có trong tài liệu của tôi. Bạn cần HR xem xét và quyết định trực tiếp.

---

Bạn có muốn gửi yêu cầu cho HR để hỗ trợ trực tiếp không? (**Có** / **Không**)"

User: "Có"
Bot → nodemailer.sendMail({
  from: "PolicyBot <bot@nois.vn>",
  to: HR_EMAIL,
  subject: "[PolicyBot Ticket] Yêu cầu hỗ trợ từ Nguyễn Văn A — 11/05/2026 14:22",
  html: "<h2>PolicyBot — Yêu cầu hỗ trợ HR</h2>...
         <table>
           <tr><td>Nhân viên</td><td>Nguyễn Văn A</td></tr>
           <tr><td>Câu hỏi gốc</td><td>Tôi muốn xin work-from-home dài hạn từ Đà Lạt được không?</td></tr>
           <tr><td>Bot trả lời</td><td>Câu hỏi về chính sách WFH dài hạn...</td></tr>
         </table>
         <h3>Lịch sử trò chuyện đầy đủ</h3>
         <pre>...</pre>"
})
Bot: "Đã gửi yêu cầu cho HR. Bộ phận HR sẽ liên hệ bạn sớm nhất có thể."
```

- Postcondition: email tới HR_EMAIL, JSONL audit log có entry mới, pending cleared

---

**Scenario 5 — Personal data (BR-13 pre-LLM gate, skip LLM):**

```
User: "Tôi còn bao nhiêu ngày phép?"

Bot pre-LLM check:
  isPersonalDataQuestion("Tôi còn bao nhiêu ngày phép?")
  → regex match: "phép.*tôi" → true

Bot KHÔNG gọi LLM, set pendingEscalation + hiển thị:
"Câu hỏi này liên quan đến dữ liệu cá nhân của bạn, tôi không có quyền truy cập. Bạn có muốn HR hỗ trợ trực tiếp không? (**Có** / **Không**)"
```

- Postcondition: 0 LLM call, defense-in-depth ngay cả khi user lách system prompt

---

**Scenario 6 — `/direct` power user:**

```
User: "/direct Quy định nghỉ phép?"

Bot inject vào user message:
"Quy định nghỉ phép?

(Hệ thống: user dùng /direct, hãy trả lời thẳng — không [CLARIFY], không [CONFIRM])"

LLM response: "[ANSWER]Theo quy định nghỉ phép thường niên... [chi tiết]"
Bot strip tag, hiển thị
```

- Postcondition: 1 LLM call, không clarify dù câu hơi mơ hồ

---

## Open Questions còn lại (giảm sau v0.3)

> Spec đã sync với code v0.3. Các điểm dưới đây vẫn cần xác nhận chính thức trước go-live:

### Cần HR team xác nhận chính thức
- [ ] Baseline thực tế: tần suất câu hỏi nội bộ/tuần, % câu hỏi lặp lại, HR workload Q&A (để measure giảm thực tế sau go-live)
- [ ] Danh sách tài liệu policy chính thức cần nhúng vào system prompt (Phase 1) hoặc RAG (Phase 2) (xem list đã giả định ở 5.2)
- [ ] Xác nhận retention 90 ngày cho audit log JSONL là phù hợp PDPA
- [ ] Thiết kế user satisfaction survey
- [ ] Approve mức target `[ANSWER]` rate ≥ 60% cho câu hỏi đơn giản

### Cần IT admin xác nhận
- [ ] Domain production của bot
- [ ] SMTP credentials production (`SMTP_HOST`/`SMTP_USER`/`SMTP_PASS`/`HR_EMAIL`) hoặc dùng SendGrid/M365 Graph
- [ ] (Phase 2) HRM API endpoint chính xác (giả định `POST https://hrm.nois.vn/api/tickets`)
- [ ] (Phase 2) Authentication method (giả định Bearer token qua `HRM_API_KEY`)
- [ ] (Phase 2) Schema body chính xác — field names + required/optional
- [ ] (Phase 2) Cấu hình Azure Application Insights

### Cần xác nhận về Anthropic proxy
- [ ] `ANTHROPIC_BASE_URL` production endpoint
- [ ] `ANTHROPIC_AUTH_TOKEN` valid và đủ quota cho ~500 calls/ngày
- [ ] Proxy support adaptive thinking / extended thinking không (Phase 2)
- [ ] Rate limit, timeout, error codes chính thức từ proxy provider
- [ ] (Phase 2) Có thể switch sang RAG (file search / vector DB) để giảm size system prompt và mở rộng tài liệu policy
