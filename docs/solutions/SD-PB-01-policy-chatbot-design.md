# Solution Design — PolicyBot

> **Phiên bản:** 1.0 — 2026-05-15
> **Người phụ trách:** IT / AIQ Team
> **Đối tượng đọc:** Developer, IT Infrastructure, DevOps

---

## 1. Kiến trúc tổng quan

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Microsoft Teams                              │
│                                                                     │
│   Nhân viên nhắn tin → PolicyBot App (sideloaded)                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTPS (Bot Framework protocol)
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Azure Bot Service                              │
│              (xác thực, route message đến endpoint)                │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ POST /api/messages
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    PolicyBot Server (Python)                        │
│                    agents/policybot/app.py — port 3978             │
│                                                                     │
│   ┌─────────────┐    ┌──────────────┐    ┌────────────────────┐   │
│   │  bot.py     │───▶│ vector_index │    │  ticket_service    │   │
│   │ (state mgr) │    │ (chromadb)   │    │  (Graph/SMTP)      │   │
│   └──────┬──────┘    └──────────────┘    └────────────────────┘   │
│          │                                                          │
│   ┌──────▼──────┐    ┌──────────────┐                             │
│   │anthropic_   │───▶│  Claude API  │                             │
│   │client.py    │    │  (Anthropic) │                             │
│   └─────────────┘    └──────────────┘                             │
└─────────────────────────────────────────────────────────────────────┘
                               │
                    ┌──────────┴──────────┐
                    ▼                     ▼
           ┌──────────────┐     ┌──────────────────┐
           │  chromadb    │     │  HR mailbox       │
           │  (local dir) │     │  (email ticket)   │
           └──────────────┘     └──────────────────┘
```

**Các thành phần chính:**

| Thành phần | Vai trò |
|---|---|
| Microsoft Teams | Giao diện người dùng — nhân viên nhắn tin tại đây |
| Azure Bot Service | Cầu nối xác thực giữa Teams và server bot |
| PolicyBot Server | Xử lý logic, gọi LLM, quản lý trạng thái hội thoại |
| chromadb | Lưu vector embeddings của tài liệu policy |
| Claude API (Anthropic) | Mô hình LLM sinh câu trả lời |
| Graph API / SMTP | Gửi ticket email đến HR khi cần |

---

## 2. Tích hợp Microsoft Teams

### 2.1 Yêu cầu trước khi bắt đầu

- Azure subscription với quyền tạo Bot Service và App Registration
- Server/VM có IP public hoặc domain để đặt messaging endpoint (hoặc dev tunnel khi test)
- Python 3.11+ đã cài

### 2.2 Các bước tích hợp

#### Bước 1 — Đăng ký App trên Azure AD

1. Vào **Azure Portal → App registrations → New registration**
2. Đặt tên (ví dụ: `PolicyBot`), chọn **Single tenant**
3. Sau khi tạo xong, ghi lại:
   - **Application (client) ID** → đây là `BOT_APP_ID`
4. Vào **Certificates & secrets → New client secret** → ghi lại secret value → đây là `BOT_APP_PASSWORD`

#### Bước 2 — Tạo Azure Bot Service

1. Vào **Azure Portal → Create a resource → Azure Bot**
2. Điền thông tin:
   - **Bot handle:** tên định danh (ví dụ `nois-policybot`)
   - **Messaging endpoint:** `https://<domain-server>/api/messages`
   - **Microsoft App ID:** dán `BOT_APP_ID` từ bước 1
3. Sau khi tạo xong, vào **Channels → Microsoft Teams → Enable**

#### Bước 3 — Deploy server bot

```bash
# Clone repo, tạo .env từ .env.example
cp .env.example .env
# Điền BOT_APP_ID, BOT_APP_PASSWORD, ANTHROPIC_API_KEY...

# Chạy bot
uv run python -m agents.policybot.app
```

Server lắng nghe tại `http://0.0.0.0:3978/api/messages`.

Nếu server chạy local (không có IP public), dùng **dev tunnel**:

```bash
# Cài Azure Dev Tunnels CLI
devtunnel create --allow-anonymous
devtunnel port create -p 3978
devtunnel host
# → Lấy URL dạng https://xxx.devtunnels.ms → dùng làm messaging endpoint
```

#### Bước 4 — Cài bot vào Teams

**Cách 1 — Sideload (dev/test):**
1. Tạo file `manifest.zip` gồm: `manifest.json`, `icon_color.png`, `icon_outline.png`
2. Trong `manifest.json`, điền `botId` = `BOT_APP_ID`, `validDomains` = domain server
3. Vào Teams → **Apps → Manage your apps → Upload a custom app**
4. Upload `manifest.zip`

**Cách 2 — Publish lên org app catalog (production):**
1. Vào **Teams Admin Center → Teams apps → Manage apps → Upload**
2. IT admin phê duyệt → nhân viên cài từ **Apps → Built for your org**

---

## 3. Luồng xử lý câu hỏi (RAG Pipeline)

Khi nhân viên gửi tin nhắn, bot xử lý theo 4 bước:

```
Nhân viên gửi tin
        │
        ▼
[1] Bot nhận message qua Bot Framework
    - Lưu vào conversation log (in-memory, TTL 24h)
    - Lấy toàn bộ lịch sử hội thoại
        │
        ▼
[2] Retrieval — Tìm kiếm tài liệu liên quan
    - Embed câu hỏi của user → vector
    - Tìm top-K chunks gần nhất trong chromadb (cosine similarity)
    - Lọc: chỉ lấy chunks có similarity ≥ RAG_MIN_SIMILARITY (mặc định 0.3)
        │
        ▼
[3] LLM Call — Gọi Claude API
    - Input: system prompt + lịch sử hội thoại + chunks tìm được
    - Claude sinh response bắt đầu bằng tag: [ANSWER] / [CLARIFY] / [CONFIRM] / [ESCALATE]
        │
        ▼
[4] Route theo tag
    ├── [ANSWER]  → Gửi câu trả lời trực tiếp cho user
    ├── [CLARIFY] → Gửi câu hỏi làm rõ
    ├── [CONFIRM] → Gửi tóm tắt, hỏi "Tôi hiểu đúng không?"
    └── [ESCALATE]→ Hỏi user có muốn gửi ticket HR không
```

### 3.1 Nguồn thông tin của bot

Bot **chỉ trả lời dựa trên tài liệu đã nạp** vào chromadb — không tự bịa thông tin.

**Tài liệu được nạp như thế nào:**

```
docs/policies/*.pdf
        │
        ▼ uv run python -m shared.ingest_cli
        │
┌───────────────────────┐
│ 1. Parse PDF          │  pdfplumber đọc text theo trang
│ 2. Chia chunks        │  Tách theo section/heading (~500 tokens/chunk)
│ 3. Embed              │  sentence-transformers hoặc remote API → float vector
│ 4. Lưu vào chromadb   │  Persist tại VECTOR_INDEX_DIR (mặc định: vector_index/)
└───────────────────────┘
```

**Khi có tài liệu mới hoặc tài liệu cũ thay đổi:**

```bash
# Xóa index cũ và build lại
uv run python -m shared.ingest_cli --rebuild
```

### 3.2 Cách chunks được inject vào LLM

Mỗi chunk được đưa vào message của user theo dạng:

```
<retrieved>
[Nguồn: NOIS_HR_POLICY_xxx.pdf — Mục: 3.2 Phụ cấp công tác]
Nội dung chunk...
</retrieved>

Câu hỏi của user...
```

Claude đọc `<retrieved>` block trước khi trả lời — đảm bảo câu trả lời bám sát tài liệu thực.

---

## 4. Luồng escalate ticket đến HR

Khi bot trả về `[ESCALATE]` và user xác nhận muốn gửi ticket:

```
Bot hỏi: "Bạn có muốn gửi yêu cầu HR không? (Có / Không)"
        │
  User: Có
        │
        ▼
ticket_service.py — send_ticket_to_hr()
        │
        ├── Nếu GRAPH_CLIENT_ID có trong .env:
        │       Microsoft Graph API
        │       POST /users/{GRAPH_SENDER_EMAIL}/sendMail
        │       → Email gửi đến HR_EMAIL
        │
        └── Nếu không (fallback):
                SMTP (Gmail hoặc SMTP server khác)
                → Email gửi đến HR_EMAIL
```

Email gửi đến HR chứa:
- Tên nhân viên
- Câu hỏi ban đầu
- Toàn bộ lịch sử hội thoại (để HR không phải hỏi lại)
- Timestamp

---

## 5. Cấu hình môi trường

Toàn bộ cấu hình qua file `.env`:

### Bot Framework

| Biến | Mô tả |
|---|---|
| `BOT_APP_ID` | Microsoft App ID từ Azure App Registration |
| `BOT_APP_PASSWORD` | Client Secret của app |

### Anthropic (LLM)

| Biến | Mô tả | Mặc định |
|---|---|---|
| `ANTHROPIC_API_KEY` | API key của Anthropic | bắt buộc |
| `ANTHROPIC_MODEL` | Model ID | `claude-sonnet-4-6` |

### RAG (Retrieval)

| Biến | Mô tả | Mặc định |
|---|---|---|
| `VECTOR_INDEX_DIR` | Thư mục lưu chromadb | `vector_index` |
| `RAG_TOP_K` | Số chunks lấy mỗi lượt | `3` |
| `RAG_MIN_SIMILARITY` | Ngưỡng similarity tối thiểu | `0.3` |
| `EMBEDDING_ENDPOINT_URL` | Remote embedding API (nếu có) | local model |
| `EMBEDDING_API_KEY` | API key cho remote embedding | — |
| `EMBEDDING_MODEL_NAME` | Tên model embedding | — |

### Email Escalation — Cách 1: Microsoft Graph API (khuyến nghị với Office 365)

| Biến | Mô tả |
|---|---|
| `GRAPH_TENANT_ID` | Azure AD Tenant ID của công ty |
| `GRAPH_CLIENT_ID` | App Registration Client ID (cần quyền `Mail.Send`) |
| `GRAPH_CLIENT_SECRET` | App Registration Client Secret |
| `GRAPH_SENDER_EMAIL` | Địa chỉ email đứng tên gửi (ví dụ `bot@nois.vn`) |
| `HR_EMAIL` | Địa chỉ HR nhận ticket |

### Email Escalation — Cách 2: SMTP (Gmail fallback)

| Biến | Mô tả |
|---|---|
| `SMTP_HOST` | `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | Gmail gửi đi |
| `SMTP_PASSWORD` | Gmail App Password (không phải mật khẩu Gmail thường) |
| `HR_EMAIL` | Địa chỉ HR nhận ticket |

> Nếu `GRAPH_CLIENT_ID` được set, Graph API được dùng. Nếu không → tự động fallback sang SMTP.

---

## 6. Cấu trúc thư mục

```
internal-chatbot-ms-team/
├── agents/
│   └── policybot/
│       ├── app.py          # aiohttp server, port 3978
│       ├── bot.py          # ActivityHandler, state machine
│       ├── cli.py          # CLI test local (không cần Teams)
│       └── welcome_message.py
├── shared/
│   ├── anthropic_client.py # Gọi Claude API
│   ├── conversation_log.py # Lưu lịch sử hội thoại (in-memory, TTL 24h)
│   ├── vector_index.py     # chromadb wrapper
│   ├── ingest.py           # Parse PDF → chunks → embed
│   ├── ingest_cli.py       # CLI: uv run python -m shared.ingest_cli
│   ├── ticket_service.py   # Gửi email HR (Graph API / SMTP)
│   └── audit_log.py        # Log escalation ra file
├── prompts/
│   └── policy-bot-system.md  # System prompt của PolicyBot
├── docs/
│   └── policies/           # Đặt PDF tài liệu policy tại đây
├── vector_index/           # chromadb data (gitignored)
├── .env                    # Cấu hình local (gitignored)
└── pyproject.toml
```

---

## 7. Vận hành sau khi go-live

### Cập nhật tài liệu policy

Khi HR cập nhật policy (thêm file mới, sửa file cũ):

```bash
# 1. Copy file PDF mới vào docs/policies/
# 2. Build lại index
uv run python -m shared.ingest_cli --rebuild
# 3. Restart bot (để load index mới)
```

### Test bot không cần Teams

```bash
uv run python -m agents.policybot.cli
# → Gõ câu hỏi trực tiếp trong terminal
```

### Xem log escalation

File `escalation_log.jsonl` ghi lại mỗi lần nhân viên escalate lên HR — dùng để đánh giá tỉ lệ escalation và chất lượng bot.

---

## 8. Những điểm cần lưu ý

| Vấn đề | Chi tiết |
|---|---|
| Office 365 SMTP AUTH bị tắt | Dùng Graph API thay vì SMTP — xem mục 5 |
| Bot trả lời chậm | Embedding model load lần đầu mất ~30s — bình thường |
| Tài liệu policy thay đổi | Phải chạy lại `ingest_cli --rebuild` sau mỗi lần cập nhật PDF |
| Bot trả lời ngoài phạm vi | System prompt đã giới hạn — nếu vẫn xảy ra, cập nhật `prompts/policy-bot-system.md` |
| Hội thoại bị reset | Conversation log TTL 24h — thiết kế cố ý để bảo vệ dữ liệu |
