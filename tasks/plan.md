# Recruitment Agent — Fix Sprint Plan

> Generated: 2026-05-18 | Source: code review + spec gap analysis

## Context

Code review phát hiện spec-to-code alignment ~65–70%. Core flows hoạt động tốt. Cần fix sprint có
thứ tự ưu tiên, không re-plan từ đầu.

---

## Dependency Graph

```
[T1] fix find_duplicate call ──────────────────────┐
[T2] fix job_store auto-load ──────────────────────┼─► Checkpoint A (P0 — bot ổn định)
                                                    │
[T3] HR override command ──────────────────────────┼
[T4] compliance check (post_drafter) ──────────────┼─► Checkpoint B (P1 — Must coverage)
                                                    │
[T5] PDPA masking before save_candidate ───────────┼
[T6] atomic write + post metadata store ───────────┘─► Checkpoint C (P2 — data safety)
```

---

## T1 — Fix find_duplicate call (P0)

**Why:** `find_duplicate` import tại `bot.py:21` nhưng không bao giờ gọi → BR-7/FR-13/TC-08 không
hoạt động.

**Files:** `agents/recruitbot/bot.py`

**What to do:**
Trong `_handle_cv_screening`, sau khi lấy `result` từ `score_cv`:
1. Gọi `find_duplicate(result.candidate_email)`
2. Nếu có duplicate → thêm cảnh báo vào reply: "⚠️ Re-applicant: đã nộp [date]"
3. Vẫn lưu record mới (BR-7: không trừ điểm, HR quyết định)

**Acceptance criteria:**
- Cùng email 2 lần trong 6 tháng → reply có "⚠️ Re-applicant"
- Email mới → không có cảnh báo
- `pytest tests/test_recruit_integration.py -k duplicate`

---

## T2 — Fix job_store auto-load (P0)

**Why:** `_load_from_file()` định nghĩa nhưng không được gọi → jobs mất sau mỗi restart.

**Files:** `agents/recruitbot/job_store.py`

**What to do:**
Thêm vào cuối file, sau tất cả function definitions:
```python
_load_from_file()  # load persisted jobs on module import
```

**Acceptance criteria:**
- `JOB_STORE_DIR` có `jobs.json` → jobs load ngay sau import
- Không có file → không raise exception
- `pytest tests/test_recruit_job_store.py`

---

## T3 — HR override command (P1)

**Why:** FR-12 = Must. `CandidateRecord` đã có override fields nhưng không có command để dùng.

**Files:**
- `agents/recruitbot/candidate_store.py` — thêm `get_candidate_by_id`, `update_candidate_override`
- `agents/recruitbot/bot.py` — thêm `/override` command handler

**What to do:**

`candidate_store.py`:
```python
def get_candidate_by_id(candidate_id: str, days: int = 30) -> CandidateRecord | None:
    # scan recent JSONL files for matching candidate_id

def update_candidate_override(candidate_id: str, new_classification: str, reason: str, days: int = 30) -> bool:
    # find record → rewrite JSONL line with hr_overridden=True + override fields
    # return False if not found
```

`bot.py` — regex: `r"^/override\s+(\S+)\s+(Phù hợp|Cần xem xét|Không phù hợp)(?:\s+(.+))?$"`

Reply: "✅ Đã override: [name] → [new_class]. Lý do: [reason]"

**Acceptance criteria:**
- `/override <id> Phù hợp Xem portfolio` → record updated, reply confirm
- ID không tồn tại → thông báo lỗi
- `pytest tests/test_recruit_candidate_store.py -k override`

---

## T4 — Compliance check trong post_drafter (P1)

**Why:** FR-7 = Must. TC-05: JD có "ưu tiên nam dưới 30" → phải block + cảnh báo HR.

**Files:**
- Tạo mới: `agents/recruitbot/compliance_checker.py`
- `agents/recruitbot/post_drafter.py` — gọi check trước LLM
- `agents/recruitbot/bot.py` — handle `ComplianceError`

**What to do:**

`compliance_checker.py` — keyword regex patterns:
- Giới tính: `(ưu tiên|yêu cầu|chỉ|only).*(nam|nữ|female|male)`
- Tuổi: `(dưới|trên|under|over)\s+\d+\s*(tuổi|years?)`

```python
class ComplianceViolation:
    pattern: str
    matched_text: str

def check_compliance(text: str) -> list[ComplianceViolation]: ...
```

`post_drafter.generate_posts`: gọi `check_compliance(jd_text)` trước LLM → nếu violations → raise
`ComplianceError(violations)`.

`bot.py._handle_post_command`: catch `ComplianceError` → reply cụ thể pattern vi phạm.

**Acceptance criteria:**
- JD "ưu tiên nam" → `ComplianceError`, reply nêu pattern
- JD sạch → flow không thay đổi
- `pytest tests/test_recruit_post_drafter.py -k compliance`

---

## T5 — PDPA masking (P2)

**Why:** FR-14 = Must. NFR-5. PII (CMND/CCCD/passport) trong CV text lưu plaintext.

**Files:**
- Tạo mới: `agents/recruitbot/pdpa_masker.py`
- `agents/recruitbot/bot.py` — gọi mask trước `score_cv`

**What to do:**

`pdpa_masker.py`:
```python
_PATTERNS = [
    (r'\b\d{9}\b', '[CMND-MASKED]'),
    (r'\b\d{12}\b', '[CCCD-MASKED]'),
    (r'\b[A-Z]\d{7,8}\b', '[PASSPORT-MASKED]'),
]

def mask_pii(text: str) -> tuple[str, bool]:
    """Return (masked_text, was_modified)."""
```

`bot.py._handle_cv_screening`: `cv_text, modified = mask_pii(cv_text)` → nếu `modified=True` →
thêm vào reply "⚠️ CV có thể chứa số CMND/CCCD/hộ chiếu — đã mask trước khi lưu."

**Acceptance criteria:**
- CV có "CMND: 123456789" → lưu "[CMND-MASKED]", reply có cảnh báo
- CV sạch → không thay đổi, không cảnh báo
- `pytest tests/test_pdpa_masker.py`

---

## T6 — Atomic write + post metadata (P2)

**Why:** Race condition trong `job_store._save_to_file`. FR-10: post metadata không lưu.

**Files:**
- `agents/recruitbot/job_store.py` — atomic write via temp + `os.replace`
- Tạo mới: `agents/recruitbot/post_store.py`
- `agents/recruitbot/bot.py` — gọi `log_post` sau `generate_posts`

**What to do:**

`job_store._save_to_file` — thay `Path.write_text` bằng write-to-temp + `os.replace`:
```python
with tempfile.NamedTemporaryFile('w', dir=p.parent, delete=False, suffix='.tmp', encoding='utf-8') as f:
    f.write(json.dumps(...))
    tmp = Path(f.name)
os.replace(tmp, p)
```

`post_store.py` — JSONL log:
```python
@dataclass
class PostRecord:
    post_id: str
    job_id: str
    created_at: str
    status: str  # "draft"
    char_count: int

def log_post(record: PostRecord) -> None: ...
```

`bot.py._handle_post_command`: gọi `log_post` cho từng post sau `generate_posts`.

**Acceptance criteria:**
- Sau `/post`, có entry trong `posts-{today}.jsonl`
- `pytest tests/test_recruit_job_store.py` vẫn pass
- `pytest tests/test_recruit_post_store.py`

---

## Checkpoints

| Checkpoint | Sau tasks | Verification |
|------------|-----------|--------------|
| A | T1 + T2 | `pytest tests/` all pass; restart bot → jobs còn |
| B | T3 + T4 | FR-7, FR-12, FR-13 có test coverage; compliance block hoạt động |
| C | T5 + T6 | PII masked; post log có data; `jobs.json` không corrupt concurrent |

---

## Deferred (P3 — cần IT input)

- **Role-based authz**: cần IT cấp danh sách Teams user ID hoặc AAD group cho HR role
- **Encryption at rest**: cần quyết định key management strategy trước khi implement
