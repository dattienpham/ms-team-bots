# High-Level Solution — PolicyBot (UC-PB-01)

> **Cơ sở:** Use Case Spec UC-PB-01 v0.3 (2026-05-11)
> **Mục tiêu:** Giảm ~60-70% HR workload Q&A nội bộ bằng chatbot tích hợp MS Teams + LLM-driven triage

---

## 1. Bức tranh tổng thể (One-pager)

Nhân viên NOIS hỏi PolicyBot ngay trong MS Teams bằng tiếng Việt tự nhiên.  
**Mỗi lượt**, bot gọi Claude Sonnet 4.6 **đúng 1 lần** với toàn bộ conversation history.  
LLM tự quyết định phản hồi thông qua **1 trong 4 tag**:

| Tag | Ý nghĩa | Tỷ lệ kỳ vọng |
|---|---|---|
| `[ANSWER]` | Trả lời thẳng | ≥ 60% |
| `[CLARIFY]` | Hỏi lại để làm rõ | ~25% |
| `[CONFIRM]` | Chốt intent trước khi trả chi tiết | ~5% |
| `[ESCALATE]` | Vượt phạm vi → tạo ticket HR | < 20% |

Bot không chứa logic triage — toàn bộ "intelligence" nằm trong **system prompt + LLM**. Backend chỉ parse tag và route.

---

## 2. System Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                       NOIS Azure AD Tenant                           │
│                                                                      │
│  ┌─────────────┐     Activity      ┌───────────────────────────┐     │
│  │  MS Teams   │ ──────────────→  │   Azure Bot Service       │     │
│  │  (User UI)  │ ←──────────────  │  (Routing / Auth Channel) │     │
│  └─────────────┘     Reply        └────────────┬──────────────┘     │
│                                                │ POST /api/messages  │
│                                    ┌───────────▼───────────────┐     │
│                                    │    PolicyBot Backend       │     │
│                                    │    (Node.js + restify)     │     │
│                                    │                           │     │
│                                    │  ┌─────────────────────┐  │     │
│                                    │  │  bot.ts             │  │     │
│                                    │  │  ├─ Pre-LLM gate    │  │     │
│                                    │  │  │  (BR-13 regex)   │  │     │
│                                    │  │  ├─ buildLlmHistory │  │     │
│                                    │  │  ├─ parseLlmReply() │  │     │
│                                    │  │  └─ Router (4 tag)  │  │     │
│                                    │  ├─────────────────────┤  │     │
│                                    │  │  aiqClient.ts       │  │     │
│                                    │  │  (Anthropic SDK)    │  │     │
│                                    │  ├─────────────────────┤  │     │
│                                    │  │  conversationLog.ts │  │     │
│                                    │  │  (in-memory Map)    │  │     │
│                                    │  ├─────────────────────┤  │     │
│                                    │  │  ticketService.ts   │  │     │
│                                    │  │  (nodemailer/HRM)   │  │     │
│                                    │  ├─────────────────────┤  │     │
│                                    │  │  auditLog.ts        │  │     │
│                                    │  │  (JSONL writer)     │  │     │
│                                    │  └─────────────────────┘  │     │
│                                    └──────────┬────────────────┘     │
└──────────────────────────────────────────────┼──────────────────────┘
                                               │
                    ┌──────────────────────────┼──────────────────┐
                    │                          │                  │
          ┌─────────▼──────────┐   ┌──────────▼──────┐  ┌────────▼──────┐
          │  Anthropic Proxy   │   │  SMTP / Gmail   │  │  HRM API      │
          │  Claude Sonnet 4.6 │   │  (Phase 1)      │  │  (Phase 2)    │
          │  (via custom URL)  │   │  hr@nois.vn     │  │  hrm.nois.vn  │
          └────────────────────┘   └─────────────────┘  └───────────────┘
```

---

## 3. Core Processing Flow (Per Turn)

```
User gửi tin nhắn
        │
        ▼
[1] withConversationLock()   ← Serialize per-conversation (tránh race condition)
        │
        ▼
[2] Pre-LLM Gate (BR-13)
    isPersonalDataQuestion(text)?
        ├─ YES → set pendingEscalation, hiển thị "Dữ liệu cá nhân, cần HR"  ──→ END
        └─ NO  ──────────────────────────────────────────────────────────────────┐
                                                                                 │
        ▼ (bước 3 chỉ khi là lệnh đặc biệt)                                     │
[3] Command Router                                                               │
    /reset  → xoá log + pending, reply confirm                          ──→ END  │
    /ticket → gửi ticket thủ công (dùng pending hoặc last entry)        ──→ END  │
    /direct → inject hint vào user message                              ──→ [4]  │
    (plain) ─────────────────────────────────────────────────────────────────────┘
        │
        ▼
[4] buildLlmHistory()
    → Lấy conversation log → build messages[] (user/assistant alternating)
    → Load system prompt từ file (cached)
        │
        ▼
[5] aiqClient.messages.create()   ← 1 LLM call / turn, timeout 30s
    input: { system, messages, model, max_tokens }
    output: raw text có tag ở đầu
        │
        ├─ ERROR → graceful error message, log error                   ──→ END
        │
        ▼
[6] parseLlmReply(raw)
    → regex match ^[(ANSWER|CLARIFY|CONFIRM|ESCALATE)]
    → { action, body }
    → fallback: ANSWER nếu không có tag
        │
        ▼
[7] Tag Router
    ├─ ANSWER  → hiển thị body                                         ──→ END
    ├─ CLARIFY → hiển thị câu clarify (LLM tự handle turn sau qua history)   ──→ END
    ├─ CONFIRM → hiển thị summary intent + "Có/Không?"                  ──→ END
    └─ ESCALATE→ set pendingEscalation (TTL 5p) + append Có/Không prompt ──→ END
        │
        ▼ (nếu là turn xử lý Có/Không trong pendingEscalation)
[8] Escalation Handler
    "Có" → ticketService.sendEmail() / hrmApi.createTicket()
         → auditLog.write(JSONL)
         → reply "Đã gửi yêu cầu cho HR"
    "Không" → xoá pendingEscalation, reply "Đã huỷ"
    khác   → drop pending, treat as new message
```

---

## 4. Component Breakdown

### 4.1 `bot.ts` — Orchestrator

**Vai trò:** Entry point nhận activity từ Azure Bot Service, điều phối toàn bộ flow.

**Responsibilities:**
- `onMessage`: nhận activity → call pipeline [1] → [8]
- `onMembersAdded`: gửi welcome message + PDPA notice
- `withConversationLock()`: mutex per conversationId, tránh race condition (FR-20)
- Typing indicator (FR-17)
- `continueConversation()` pattern cho async reply (FR-6)

---

### 4.2 `aiqClient.ts` — LLM Gateway

**Vai trò:** Wrapper quanh Anthropic SDK, quản lý credentials và timeout.

**Responsibilities:**
- Khởi tạo `Anthropic({ baseURL, apiKey })` từ env
- `callLlm(system, messages)` → `messages.create()` với timeout `AIQ_TIMEOUT_MS`
- Throw typed errors để bot.ts catch

**Env:** `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_DEFAULT_SONNET_MODEL`, `LLM_MAX_TOKENS`

---

### 4.3 `conversationLog.ts` — Conversation State

**Vai trò:** Lưu history chat in-memory, build messages[] cho LLM.

**Responsibilities:**
- `Map<conversationId, ChatEntry[]>` — TTL 24h, max 100 entry (auto-prune oldest)
- `addEntry(id, role, content)` — roles: `user` / `bot`
- `buildLlmHistory(id)` → `{ role: 'user'|'assistant', content: string }[]`
- Sweep job mỗi giờ xoá conversation hết TTL (V-8)
- `reset(id)` — xoá log

> **Note:** Raw LLM response (gồm tag) được lưu vào log để LLM thấy lịch sử của chính mình ở turn sau — critical cho stateless multi-turn flow.

---

### 4.4 `personalDataDetector.ts` — Pre-LLM Safety Gate

**Vai trò:** Hard-coded regex check, chạy trước LLM, không phụ thuộc AI judgement (BR-13).

**Logic:**
```typescript
// Match: keyword_cá_nhân + possessive HOẶC possessive + keyword
const PERSONAL_KEYWORDS = /lương|thu nhập|phép|nghỉ phép|BHXH|BHYT|bảo hiểm|hợp đồng/i;
const POSSESSIVE = /của tôi|cua toi|tôi|toi/i;
// Bidirectional check
```

**Defense-in-depth:** Ngay cả khi user lách regex → system prompt hướng dẫn LLM tự `[ESCALATE]` cho câu dữ liệu cá nhân.

---

### 4.5 `ticketService.ts` — Escalation Handler

**Vai trò:** Tạo ticket HR khi escalate được xác nhận.

**Phase 1 — Email SMTP:**
```
nodemailer → SMTP_HOST:SMTP_PORT (STARTTLS/SSL)
Subject: "[PolicyBot Ticket] Yêu cầu hỗ trợ từ <name> — <timestamp>"
Body HTML: tên user + câu hỏi gốc + bot reply + full conversation log (XSS-escaped)
```

**Phase 2 — HRM REST API:**
```
POST https://hrm.nois.vn/api/tickets
Body: { requester, title, description, category, priority, conversationLog, metadata }
Auth: Bearer HRM_API_KEY
```

**Validation:** `escapeHtml()` / `escapeForJson()` trước khi build payload (V-9, V-10).

---

### 4.6 `auditLog.ts` — Audit Trail

**Vai trò:** Ghi JSONL cho mọi escalation (BR-9).

**Output:**
```jsonl
{"timestamp":"...","conversationId":"...","userName":"...","originalQuestion":"...","clarifiedIntent":"...","finalAnswer":"...","escalated":true,"ticketId":"..."}
```

**Storage:** `./logs/escalations/YYYY-MM-DD.jsonl` — rotate hàng ngày, retention 90 ngày.

---

### 4.7 System Prompt (`prompts/policy-bot-system.md`)

**Vai trò:** "Brain" của bot — chứa toàn bộ tài liệu policy NOIS + instructions cho LLM.

**Phase 1 content:**
- Tài liệu nhúng trực tiếp: Sổ tay nhân viên, Quy chế lương thưởng, Quy định nghỉ phép, BHYT-BHXH, Quy trình xin phép, Code of Conduct
- Instruction: **luôn bắt đầu response bằng đúng 1 tag** + examples cho mỗi tag
- Rule: không bịa thông tin ngoài tài liệu → escalate

**Phase 2:** Thay bằng RAG (vector DB / file search) để giảm context window và dễ cập nhật.

---

## 5. Data Flow Diagram

```
                    ┌─────────────────────────────────────────────────┐
                    │              PolicyBot Backend                   │
                    │                                                  │
User message ──────►│ bot.ts                                           │
                    │  │                                               │
                    │  ├──► personalDataDetector ──► [bypass LLM]     │
                    │  │                                               │
                    │  ├──► conversationLog.buildLlmHistory()          │
                    │  │         │                                     │
                    │  │         ▼                                     │
                    │  ├──► aiqClient.callLlm(system, messages[])      │
                    │  │         │          ▲                          │
                    │  │         │          │ prompts/policy-bot-system.md
                    │  │         ▼          │ (cached, loaded 1 lần)   │
                    │  │    LLM response                               │
                    │  │    "[TAG] body..."                            │
                    │  │         │                                     │
                    │  ├──► parseLlmReply() → { action, body }         │
                    │  │         │                                     │
                    │  │    [ANSWER] ──────────────────────────────────┼──► Teams reply
                    │  │    [CLARIFY] ─────────────────────────────────┼──► Teams reply
                    │  │    [CONFIRM] ─────────────────────────────────┼──► Teams reply
                    │  │    [ESCALATE] ───► pendingEscalation Map       │
                    │  │                        │                      │
                    │  │              user "Có" │                      │
                    │  │                        ▼                      │
                    │  └──► ticketService ──────────────────────────────┼──► SMTP / HRM
                    │            │                                     │
                    │            └──► auditLog (JSONL) ────────────────┼──► ./logs/
                    │                                                  │
                    └─────────────────────────────────────────────────┘
```

---

## 6. Tech Stack

| Layer | Technology | Ghi chú |
|---|---|---|
| **Runtime** | Node.js (TypeScript) | Compiled + run với `tsx` / `ts-node` |
| **Bot Framework** | `botbuilder` SDK + `restify` | Azure Bot Service channel |
| **LLM** | Anthropic SDK → Claude Sonnet 4.6 | Via proxy `ANTHROPIC_BASE_URL` |
| **Email** | `nodemailer` | Phase 1 — SMTP/Gmail App Password |
| **HRM API** | REST JSON | Phase 2 — `hrm.nois.vn` |
| **State** | In-memory `Map` | Phase 2 → Redis / Azure Table |
| **Testing** | `vitest` | Unit tests cho helpers, ≥ 80% coverage |
| **CLI tester** | `policybot.cli` (npm run cli) | Smoke test local, không cần Teams |
| **Deployment** | Azure Bot Service (single tenant) | Manifest sideload vào Teams |
| **Observability** | Console + JSONL | Phase 2: Azure Application Insights |

---

## 7. Phased Delivery Roadmap

### Phase 1 — MVP (Hiện tại)

```
✅ Core bot framework (bot.ts, restify, Azure Bot Service)
✅ LLM-driven triage (4 tag: ANSWER / CLARIFY / CONFIRM / ESCALATE)
✅ Pre-LLM personal data gate (BR-13)
✅ Multi-turn conversation history (in-memory, stateless LLM)
✅ Escalation → email SMTP (nodemailer)
✅ Audit log JSONL
✅ Commands: /reset, /ticket, /direct
✅ Welcome message + PDPA notice
✅ Error handling graceful (E-1 → E-12)
✅ CLI tester
```

**Còn cần trước go-live:**
- [ ] Load thực tế tài liệu policy (HR confirm danh sách + phiên bản cuối)
- [ ] SMTP credentials production
- [ ] PDPA legal review (log retention 90 ngày)
- [ ] HR acceptance test (20 câu mẫu, đánh giá ≥ 4/5)

---

### Phase 2 — Production Hardening

```
⬜ RAG (vector DB / file search) thay thế inline policy trong system prompt
   → Dễ cập nhật tài liệu, giảm context window, hỗ trợ nhiều tài liệu hơn
⬜ HRM REST API thay SMTP cho ticket
⬜ Redis / Azure Table cho conversation state (tránh mất state khi restart)
⬜ Azure Application Insights (metrics, traces, alerts)
⬜ 👍/👎 feedback reaction → trigger escalation suggestion
⬜ LLM confidence / extended thinking (nếu proxy support)
⬜ Admin dashboard: ANSWER rate, escalation rate, response time p95
```

---

## 8. Key Design Decisions

### D1: LLM-driven triage thay vì rule-based
**Quyết định:** Toàn bộ logic phân loại (khi nào ANSWER/CLARIFY/CONFIRM/ESCALATE) nằm trong LLM qua system prompt, không hard-code keyword matching.  
**Lý do:** Rule-based quá brittle với ngôn ngữ tự nhiên tiếng Việt. LLM linh hoạt hơn, maintain bằng cách sửa prompt thay vì code.  
**Trade-off:** LLM có thể quên tag → graceful fallback về ANSWER.

### D2: Stateless multi-turn qua full history
**Quyết định:** Mỗi LLM call gửi toàn bộ conversation history (`messages[]`), không lưu state trên server ngoài in-memory log.  
**Lý do:** LLM thấy context đầy đủ kể cả tag của chính mình ở turn trước → tự quyết hành động tiếp theo mà không cần state machine phức tạp.  
**Trade-off:** Context window tăng theo số turn; giảm thiểu bằng max 100 entry/conversation.

### D3: 1 LLM call / turn
**Quyết định:** Không gọi LLM nhiều lần để check, validate, hoặc reformat.  
**Lý do:** Giảm latency và cost. Tag-based output format đủ rõ ràng để parse deterministically.

### D4: Pre-LLM hard-block cho personal data
**Quyết định:** Câu hỏi dữ liệu cá nhân bị chặn bởi regex TRƯỚC khi gọi LLM.  
**Lý do:** Safety net không phụ thuộc AI judgement — defense-in-depth, tránh trường hợp LLM bị jailbreak hoặc quên rule.

### D5: Phase 1 dùng email SMTP, không dùng HRM API
**Quyết định:** Escalation gửi email tới `HR_EMAIL`, không tích hợp HRM API.  
**Lý do:** HRM API schema chưa được xác nhận. Email đơn giản, deploy nhanh, đủ cho Phase 1.

---

## 9. Risk & Mitigation

| Risk | Khả năng | Impact | Mitigation |
|---|---|---|---|
| LLM quên format tag | Thấp (system prompt rõ ràng) | Thấp | Default fallback về ANSWER |
| LLM trả lời sai policy | Trung bình | Cao | HR acceptance test trước go-live; bot note nguồn tài liệu |
| Personal data leak qua LLM | Thấp | Rất cao | Pre-LLM regex gate + system prompt rule |
| SMTP down → ticket mất | Thấp | Trung bình | Error message rõ + retry thủ công qua /ticket |
| Context window quá lớn | Trung bình (sau nhiều turn) | Trung bình | Max 100 entry/conv; Phase 2: RAG giảm system prompt |
| Memory leak khi restart | Chắc chắn | Thấp (Phase 1) | Acceptable Phase 1; Phase 2: Redis |
| PDPA compliance | Trung bình | Cao | Legal review trước go-live; welcome notice; /reset opt-out |
| User lách regex (personal data) | Thấp | Trung bình | Defense-in-depth: LLM cũng được train tự ESCALATE |

---

## 10. Success Metrics (Go-Live + 3 tháng)

| Metric | Target | Đo bằng |
|---|---|---|
| `[ANSWER]` rate | ≥ 60% | Log analysis |
| Response time p95 | < 10s (ANSWER), < 25s (overall) | Server logs |
| HR Q&A workload | Giảm ≥ 60% | HR self-report monthly |
| User satisfaction | ≥ 4/5 | Monthly survey |
| Escalation rate | < 20% | JSONL audit log |
| Uptime (T2-T6, 8-18h) | > 99% | Azure monitoring |
