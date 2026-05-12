# PolicyBot (Python)

Internal Policy Chatbot for MS Teams — Python port of the TypeScript v0.3 implementation at `C:\code\teams-bot`.

LLM-driven smart triage: 1 Claude call per turn, the model decides via tag (`[ANSWER]`/`[CLARIFY]`/`[CONFIRM]`/`[ESCALATE]`) how to route each response.

## Quick start

```bash
# 1. Install deps (creates .venv automatically)
uv sync

# 2. Set up env
cp .env.example .env
# edit .env — set ANTHROPIC_BASE_URL, ANTHROPIC_AUTH_TOKEN, SMTP creds, etc.

# 3a. Run the bot server
uv run python -m policybot.app

# 3b. Or test interactively via CLI (no Teams needed)
uv run python -m policybot.cli

# 4. Run tests
uv run pytest -v

# 5. Coverage report
uv run pytest --cov=policybot --cov-report=term-missing
```

## Project layout

```
policybot/                       # main package
├── anthropic_client.py          # Claude LLM client + system prompt loader + RAG formatter
├── audit_log.py                 # JSONL escalation audit (file-per-day)
├── bot.py                       # State machine + Bot Framework ActivityHandler + RAG retrieval
├── conversation_log.py          # In-memory per-conversation chat log
├── personal_data_detector.py    # BR-13 regex hard-block gate
├── ticket_service.py            # SMTP email ticket sender
├── welcome_message.py           # Welcome string for new users
├── ingest.py                    # PDF → chunks via opendataloader-pdf
├── vector_index.py              # sentence-transformers + chromadb wrapper
├── ingest_cli.py                # CLI: rebuild vector index from docs/policies/
├── app.py                       # aiohttp server entrypoint
└── cli.py                       # Local CLI tester
prompts/policy-bot-system.md     # Claude system prompt (tag behavior + RAG rules)
manifest/                        # Teams app manifest for sideloading
docs/policies/                   # PDF policy files (gitignored, drop here)
vector_index/                    # chromadb persistent dir (gitignored)
tests/                           # pytest unit tests + sample PDF fixture
docs/superpowers/plans/          # Implementation plans
```

## Env vars

See `.env.example`. Required:

| Var | Purpose |
|-----|---------|
| `MICROSOFT_APP_ID` / `MICROSOFT_APP_PASSWORD` | Bot Framework auth (from Azure Bot Service) |
| `ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN` | LLM via proxy |
| `ANTHROPIC_DEFAULT_SONNET_MODEL` | Model ID (default `claude-sonnet-4-6`) |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` / `HR_EMAIL` | HR ticket email (use Gmail App Password) |
| `AUDIT_LOG_DIR` | Where escalation JSONL files land (default `./logs/escalations`) |
| `POLICIES_DIR` | Where PDFs live (default `./docs/policies`) |
| `VECTOR_INDEX_DIR` | Where chromadb persists (default `./vector_index`) |
| `EMBEDDING_MODEL` | sentence-transformers model name (default `distiluse-base-multilingual-cased-v1`) |
| `RAG_TOP_K` | Number of chunks to retrieve per query (default 3) |
| `RAG_MIN_SIMILARITY` | Minimum cosine similarity threshold (default 0.3) |

## How the tag routing works

Each turn:
1. Bot pre-checks BR-13 (personal data regex) — bypass LLM if match
2. Retrieve top-k relevant chunks from vector index (if PDFs indexed)
3. Send full conversation history + retrieved chunks to Claude with system prompt
4. Parse response: must start with `[ANSWER]`, `[CLARIFY]`, `[CONFIRM]`, or `[ESCALATE]`
5. Route:
   - `[ANSWER]` → strip tag, display body, end turn
   - `[CLARIFY]` → strip tag, display question, await user reply (no state needed — LLM sees history)
   - `[CONFIRM]` → strip tag, display intent summary, await Có/Không
   - `[ESCALATE]` → set pending escalation, prompt user to confirm sending HR ticket

## PDF document search (RAG)

PolicyBot tra cứu nội dung từ PDF policy đã được index.

**Setup:**
1. Cài Java 11+ (yêu cầu của opendataloader-pdf): https://adoptium.net/
2. Drop file PDF vào `docs/policies/`
3. Build index:

```bash
uv run python -m policybot.ingest_cli --reset
```

Lần đầu chạy sẽ download embedding model (~120MB) và spawn JVM (chậm ~30s). Lần sau cache lại.

**Update index:**
- Thêm PDF mới: `uv run python -m policybot.ingest_cli` (incremental upsert)
- Wipe + rebuild: `uv run python -m policybot.ingest_cli --reset`

**Cách bot dùng:**
Mỗi user query → embed → chromadb top-k (default 3) → inject chunks vào user message → Claude trả lời + cite `[Document N]`. Cấu hình qua `RAG_TOP_K` và `RAG_MIN_SIMILARITY` trong `.env`.

**Vector index** lưu tại `./vector_index/` (gitignored). Xoá folder để reset hoàn toàn.

## Commands

- `/reset` — clear conversation log and pending state
- `/ticket` — send current question as HR ticket
- `/direct <question>` — bypass clarify, get direct answer

## Architecture reference

- Spec: `C:\code\teams-bot\docs\use-cases\UC-PB-01-policy-chatbot.md` v0.3
- Port plan: `docs/superpowers/plans/2026-05-11-port-bot-to-python.md`

## Out of scope (future work)

- Phase 2: HRM REST API integration (replaces SMTP email)
- Persistent state (Redis/Azure Table) — currently in-memory only
- OCR for scanned PDFs (opendataloader-pdf supports it via hybrid mode)
- Incremental re-index based on PDF mtime
