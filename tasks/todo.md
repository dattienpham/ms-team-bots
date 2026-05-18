# Recruitment Agent — Fix Sprint Todo

> Priority: P0 → P1 → P2. Mỗi task là một vertical slice hoàn chỉnh (có test).

## P0 — Silent Bugs (làm trước)

- [ ] **T1** — Fix `find_duplicate` không bao giờ được gọi
  - File: `agents/recruitbot/bot.py` (`_handle_cv_screening`)
  - Test: `pytest tests/test_recruit_integration.py -k duplicate`

- [ ] **T2** — Fix `job_store` không load file khi khởi động
  - File: `agents/recruitbot/job_store.py` (thêm `_load_from_file()` ở module level)
  - Test: `pytest tests/test_recruit_job_store.py`

> ✅ Checkpoint A: `pytest tests/` all pass

## P1 — Must Features chưa implement

- [ ] **T3** — HR override command (`/override <id> <class> [reason]`)
  - Files: `agents/recruitbot/candidate_store.py`, `agents/recruitbot/bot.py`
  - Test: `pytest tests/test_recruit_candidate_store.py -k override`

- [ ] **T4** — Compliance check trong post_drafter (FR-7)
  - Files: `agents/recruitbot/compliance_checker.py` (mới), `agents/recruitbot/post_drafter.py`, `agents/recruitbot/bot.py`
  - Test: `pytest tests/test_recruit_post_drafter.py -k compliance`

> ✅ Checkpoint B: FR-7, FR-12, FR-13 có test coverage

## P2 — Data Safety

- [ ] **T5** — PDPA masking trước khi lưu CV (FR-14)
  - Files: `agents/recruitbot/pdpa_masker.py` (mới), `agents/recruitbot/bot.py`
  - Test: `pytest tests/test_pdpa_masker.py`

- [ ] **T6** — Atomic write job_store + post metadata log (FR-10)
  - Files: `agents/recruitbot/job_store.py`, `agents/recruitbot/post_store.py` (mới), `agents/recruitbot/bot.py`
  - Test: `pytest tests/test_recruit_job_store.py tests/test_recruit_post_store.py`

> ✅ Checkpoint C: Data safety verified

## Deferred (cần IT input)

- [ ] Role-based authz (Teams user ID / AAD group từ IT)
- [ ] Encryption at rest (quyết định key management)
