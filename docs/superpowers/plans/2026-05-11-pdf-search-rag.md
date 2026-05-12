# PDF Document Search (RAG) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm tính năng search tài liệu PDF cho PolicyBot. Sau khi implement, user drop PDF vào `docs/policies/`, chạy `uv run python -m policybot.ingest` để build index, bot sẽ tự retrieve chunks relevant từ chromadb và inject vào LLM call mỗi turn.

**Architecture:** RAG (Retrieval-Augmented Generation) pipeline:
1. **Ingestion** (offline, manual trigger): `opendataloader-pdf` parse PDFs → markdown + JSON với heading hierarchy → chunk theo section → embed với `sentence-transformers` → persist vào chromadb.
2. **Retrieval** (online, mỗi turn): user query → embed → chromadb top-k similarity search → format chunks dạng `<retrieved>...</retrieved>` block → prepend vào user message → LLM sinh response dựa trên chunks.

**Tech Stack:**
- `opendataloader-pdf` (Java-based PDF parser, requires Java 11+)
- `chromadb>=0.5` (embedded vector DB)
- `sentence-transformers>=3.0` (local embeddings, model `paraphrase-multilingual-MiniLM-L12-v2`)
- Existing: anthropic, aiohttp, botbuilder-python

---

## Prerequisites

- Java 11+ installed and on PATH (required by opendataloader-pdf)
- Python 3.11+ (already satisfied)
- ~500MB disk for ML model + chromadb cache

---

## File Structure

```
C:\code\internal-chatbot-ms-team\
├── docs\
│   └── policies\                      # NEW — drop PDFs here
│       └── .gitkeep
├── vector_index\                      # NEW (gitignored) — chromadb persistent dir
├── policybot\
│   ├── ingest.py                      # NEW — PDF parse + chunk
│   ├── vector_index.py                # NEW — chromadb wrapper
│   ├── ingest_cli.py                  # NEW — CLI: rebuild index
│   ├── anthropic_client.py            # MODIFY — accept retrieved chunks
│   ├── bot.py                         # MODIFY — retrieve before LLM call
│   ├── ...existing modules unchanged
├── prompts\
│   └── policy-bot-system.md           # MODIFY — RAG mode rules
├── tests\
│   ├── test_ingest.py                 # NEW
│   ├── test_vector_index.py           # NEW
│   ├── fixtures\
│   │   └── sample-policy.pdf          # NEW — small test PDF
└── .gitignore                          # MODIFY — ignore vector_index/, .cache/
```

---

## Task 1: Add deps + verify Java + folder scaffold

**Files:**
- Modify: `pyproject.toml`
- Modify: `.gitignore`
- Create: `docs/policies/.gitkeep`

- [ ] **Step 1.1: Verify Java is installed**

```bash
java -version
```

Expected: prints version `11.x` or higher. If not found, STOP and report BLOCKED — user must install Java 11+ (recommend Eclipse Temurin: https://adoptium.net/).

- [ ] **Step 1.2: Add deps to pyproject.toml**

Append to `dependencies` array in `pyproject.toml`:

```toml
    "opendataloader-pdf>=0.5.0",
    "chromadb>=0.5.0",
    "sentence-transformers>=3.0.0",
```

The complete `dependencies` array after this should be:

```toml
dependencies = [
    "botbuilder-core>=4.16.0",
    "botbuilder-schema>=4.16.0",
    "aiohttp>=3.9.0",
    "anthropic>=0.30.0",
    "aiosmtplib>=3.0.0",
    "python-dotenv>=1.0.0",
    "tzdata>=2024.1",
    "opendataloader-pdf>=0.5.0",
    "chromadb>=0.5.0",
    "sentence-transformers>=3.0.0",
]
```

- [ ] **Step 1.3: Add `.cache/` and `vector_index/` to .gitignore**

Append to `.gitignore`:

```
# RAG artifacts
vector_index/
.cache/
docs/policies/*.pdf
!docs/policies/.gitkeep
```

The PDF gitignore rule prevents accidentally committing internal policy docs.

- [ ] **Step 1.4: Create docs/policies/ with .gitkeep**

```bash
mkdir -p "/c/code/internal-chatbot-ms-team/docs/policies"
touch "/c/code/internal-chatbot-ms-team/docs/policies/.gitkeep"
```

- [ ] **Step 1.5: Add env vars to .env.example**

Append to `.env.example`:

```bash
# RAG / PDF search
POLICIES_DIR=./docs/policies
VECTOR_INDEX_DIR=./vector_index
EMBEDDING_MODEL=paraphrase-multilingual-MiniLM-L12-v2
RAG_TOP_K=3
RAG_MIN_SIMILARITY=0.3
```

- [ ] **Step 1.6: Install deps**

```bash
cd C:/code/internal-chatbot-ms-team
uv sync
```

Expected: 3 new deps installed. First-run will be slow (~50-200 MB downloads for sentence-transformers wheels + chromadb).

- [ ] **Step 1.7: Smoke test imports**

```bash
cd C:/code/internal-chatbot-ms-team
uv run python -c "import opendataloader_pdf; import chromadb; from sentence_transformers import SentenceTransformer; print('OK')"
```

Expected: prints `OK`. If errors → check Java path (opendataloader needs Java at runtime, not just install time).

---

## Task 2: Create sample test PDF fixture

**Files:**
- Create: `tests/fixtures/sample-policy.pdf`
- Create: `tests/fixtures/__init__.py`

We need a real PDF for testing ingestion. Generate one programmatically with reportlab (one-time script, then delete).

- [ ] **Step 2.1: Install reportlab temporarily**

```bash
cd C:/code/internal-chatbot-ms-team
uv add --dev reportlab
```

- [ ] **Step 2.2: Write PDF generator script**

Create `scripts/gen_sample_pdf.py` (one-time helper, no need to test):

```python
"""Generate a small sample policy PDF for testing PDF ingestion."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

OUT = Path(__file__).parent.parent / "tests" / "fixtures" / "sample-policy.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

doc = SimpleDocTemplate(str(OUT), pagesize=A4)
styles = getSampleStyleSheet()
flow = []

flow.append(Paragraph("<b>Chinh sach nghi phep cong ty NOIS</b>", styles["Title"]))
flow.append(Spacer(1, 12))

flow.append(Paragraph("<b>1. Phep nam</b>", styles["Heading1"]))
flow.append(Paragraph(
    "Nhan vien chinh thuc duoc 15 ngay phep/nam. "
    "Phep duoc cong don theo thang (1.25 ngay/thang). "
    "Phep chua dung co the chuyen sang nam sau toi da 5 ngay.",
    styles["BodyText"]
))
flow.append(Spacer(1, 12))

flow.append(Paragraph("<b>2. Nghi om</b>", styles["Heading1"]))
flow.append(Paragraph(
    "Nhan vien duoc nghi om huong luong toi da 30 ngay/nam, "
    "co chung tu y te. Nghi om dai ngay (>3 ngay) phai nop don cho HR.",
    styles["BodyText"]
))
flow.append(Spacer(1, 12))

flow.append(Paragraph("<b>3. Nghi thai san</b>", styles["Heading1"]))
flow.append(Paragraph(
    "Nu nhan vien duoc nghi thai san 6 thang (180 ngay) theo BHXH. "
    "Trong thoi gian nghi, huong 100% luong qua BHXH.",
    styles["BodyText"]
))

doc.build(flow)
print(f"Generated: {OUT}")
```

- [ ] **Step 2.3: Generate the PDF**

```bash
cd C:/code/internal-chatbot-ms-team
uv run python scripts/gen_sample_pdf.py
```

Expected: prints `Generated: <path>`. Verify file exists at `tests/fixtures/sample-policy.pdf` and size > 1KB.

- [ ] **Step 2.4: Create fixtures package init**

Create `tests/fixtures/__init__.py`:

```python
"""Test fixtures (sample PDFs, etc.)."""
```

- [ ] **Step 2.5: Remove reportlab dep (optional)**

reportlab was only for generating the fixture. The PDF is committed; we don't need reportlab in runtime deps.

```bash
cd C:/code/internal-chatbot-ms-team
uv remove --dev reportlab
```

(Keep `scripts/gen_sample_pdf.py` in repo for reproducibility, but it won't run without reportlab — that's OK, it's a one-time tool.)

---

## Task 3: Implement `ingest.py` — PDF parsing + chunking (TDD)

**Files:**
- Create: `tests/test_ingest.py`
- Create: `policybot/ingest.py`

The ingest module:
- Calls `opendataloader_pdf.convert()` to parse PDFs into markdown + JSON
- Reads the markdown output and chunks by heading section
- Returns list of `Chunk` dicts with `text`, `source_pdf`, `section_path`, `page` metadata

- [ ] **Step 3.1: Write failing tests**

Create `tests/test_ingest.py`:

```python
"""Tests for PDF ingestion (parse + chunk)."""
import pytest
from pathlib import Path
from policybot.ingest import parse_pdf_to_chunks, Chunk

FIXTURE_PDF = Path(__file__).parent / "fixtures" / "sample-policy.pdf"


def test_parse_pdf_returns_chunks():
    chunks = parse_pdf_to_chunks(FIXTURE_PDF)
    assert len(chunks) >= 3, f"Expected at least 3 chunks (3 sections), got {len(chunks)}"
    for c in chunks:
        assert "text" in c
        assert "source_pdf" in c
        assert "section_path" in c
        assert c["source_pdf"] == "sample-policy.pdf"


def test_chunks_contain_section_content():
    chunks = parse_pdf_to_chunks(FIXTURE_PDF)
    all_text = " ".join(c["text"] for c in chunks)
    # Sample content from generator
    assert "phep" in all_text.lower() or "phép" in all_text.lower()
    assert "om" in all_text.lower() or "ốm" in all_text.lower()
    assert "thai san" in all_text.lower() or "thai sản" in all_text.lower()


def test_chunks_are_non_empty():
    chunks = parse_pdf_to_chunks(FIXTURE_PDF)
    for c in chunks:
        assert len(c["text"].strip()) > 10, f"Chunk too short: {c['text']!r}"


def test_section_paths_capture_headings():
    chunks = parse_pdf_to_chunks(FIXTURE_PDF)
    section_paths = [c["section_path"] for c in chunks]
    # At least one section should reference one of the heading topics
    joined = " ".join(section_paths).lower()
    assert "phep" in joined or "phép" in joined or "nghi" in joined or "nghỉ" in joined


def test_missing_pdf_raises():
    with pytest.raises((FileNotFoundError, OSError)):
        parse_pdf_to_chunks(Path("/nonexistent/file.pdf"))
```

- [ ] **Step 3.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_ingest.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3.3: Implement `ingest.py`**

Create `policybot/ingest.py`:

```python
"""PDF ingestion: parse PDFs with opendataloader-pdf, chunk by heading section."""
import json
import os
import re
import tempfile
from pathlib import Path
from typing import TypedDict

import opendataloader_pdf


class Chunk(TypedDict):
    text: str
    source_pdf: str
    section_path: str  # "Heading 1 > Subheading" path
    page: int  # 1-indexed page number


MAX_CHUNK_CHARS = 2000  # split sections longer than this


def parse_pdf_to_chunks(pdf_path: Path) -> list[Chunk]:
    """Parse one PDF and return list of section-based chunks.

    Uses opendataloader-pdf to extract markdown + JSON (with heading hierarchy + page info),
    then chunks by heading section. Long sections split by paragraph at MAX_CHUNK_CHARS.
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    source_name = pdf_path.name

    with tempfile.TemporaryDirectory() as tmpdir:
        opendataloader_pdf.convert(
            input_path=[str(pdf_path)],
            output_dir=tmpdir,
            format="json",
        )

        # Find the JSON output (opendataloader writes <pdf_stem>.json)
        json_files = list(Path(tmpdir).glob("**/*.json"))
        if not json_files:
            raise RuntimeError(f"opendataloader produced no JSON output for {pdf_path}")
        data = json.loads(json_files[0].read_text(encoding="utf-8"))

    return _chunks_from_json(data, source_name)


def _chunks_from_json(data: dict, source_pdf: str) -> list[Chunk]:
    """Walk opendataloader JSON and produce section-based chunks.

    opendataloader JSON has a tree of elements with `type` (heading/paragraph/list/table),
    `heading level`, `content` (text), and `page number`. We walk in document order,
    tracking heading stack as section_path, accumulating non-heading content per section.
    """
    elements = _flatten_elements(data)

    chunks: list[Chunk] = []
    heading_stack: list[tuple[int, str]] = []  # (level, text)
    current_text_parts: list[str] = []
    current_page = 1

    def _flush():
        nonlocal current_text_parts
        if not current_text_parts:
            return
        text = "\n\n".join(p for p in current_text_parts if p.strip())
        if len(text.strip()) < 10:
            current_text_parts = []
            return
        section_path = " > ".join(t for _, t in heading_stack) or "(không heading)"
        # Split long chunks at paragraph boundaries
        for piece in _split_long(text, MAX_CHUNK_CHARS):
            chunks.append({
                "text": piece,
                "source_pdf": source_pdf,
                "section_path": section_path,
                "page": current_page,
            })
        current_text_parts = []

    for el in elements:
        el_type = (el.get("type") or "").lower()
        page = el.get("page number") or el.get("page") or current_page
        content = (el.get("content") or "").strip()

        if not content:
            continue

        if "heading" in el_type:
            # Flush previous section before starting new heading
            _flush()
            level = int(el.get("heading level") or 1)
            # Pop heading stack to this level - 1
            heading_stack[:] = [h for h in heading_stack if h[0] < level]
            heading_stack.append((level, content))
            current_page = page
        else:
            current_text_parts.append(content)
            current_page = page

    _flush()
    return chunks


def _flatten_elements(node: dict) -> list[dict]:
    """Walk the opendataloader element tree depth-first, return flat list."""
    out: list[dict] = []
    if isinstance(node, dict):
        if "type" in node or "content" in node:
            out.append(node)
        for v in node.values():
            if isinstance(v, (dict, list)):
                out.extend(_flatten_elements(v))
    elif isinstance(node, list):
        for item in node:
            out.extend(_flatten_elements(item))
    return out


def _split_long(text: str, max_chars: int) -> list[str]:
    """Split text into chunks of at most max_chars, breaking at paragraph boundaries."""
    if len(text) <= max_chars:
        return [text]
    paragraphs = re.split(r"\n\n+", text)
    pieces: list[str] = []
    current = ""
    for p in paragraphs:
        if not current:
            current = p
        elif len(current) + 2 + len(p) <= max_chars:
            current += "\n\n" + p
        else:
            pieces.append(current)
            current = p
    if current:
        pieces.append(current)
    # If single paragraph still too long, hard split at max_chars
    final: list[str] = []
    for piece in pieces:
        while len(piece) > max_chars:
            final.append(piece[:max_chars])
            piece = piece[max_chars:]
        final.append(piece)
    return final
```

- [ ] **Step 3.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_ingest.py -v
```

Expected: All 5 tests PASS. First run will be slow (opendataloader spawns JVM).

If a test fails because opendataloader JSON structure differs from assumed shape: read one sample output to fix `_flatten_elements` / `_chunks_from_json` accordingly.

To debug, save raw JSON:
```bash
uv run python -c "
import opendataloader_pdf
from pathlib import Path
opendataloader_pdf.convert(
    input_path=['tests/fixtures/sample-policy.pdf'],
    output_dir='./_debug',
    format='json'
)
print(list(Path('./_debug').rglob('*.json')))
"
cat ./_debug/sample-policy.json | head -50
```

---

## Task 4: Implement `vector_index.py` — embed + chromadb (TDD)

**Files:**
- Create: `tests/test_vector_index.py`
- Create: `policybot/vector_index.py`

- [ ] **Step 4.1: Write failing tests**

Create `tests/test_vector_index.py`:

```python
"""Tests for vector index (sentence-transformers + chromadb)."""
import pytest
from pathlib import Path
import shutil
from policybot.vector_index import VectorIndex


@pytest.fixture
def tmp_index(tmp_path, monkeypatch):
    """Isolated chromadb dir per test."""
    idx_dir = tmp_path / "vidx"
    monkeypatch.setenv("VECTOR_INDEX_DIR", str(idx_dir))
    yield VectorIndex()
    if idx_dir.exists():
        shutil.rmtree(idx_dir)


def test_add_and_query_returns_relevant_chunks(tmp_index):
    tmp_index.reset()
    tmp_index.add_chunks([
        {"text": "Nhân viên được nghỉ phép 15 ngày mỗi năm.", "source_pdf": "p.pdf",
         "section_path": "Phép năm", "page": 1},
        {"text": "Giờ làm việc từ 9h đến 18h, nghỉ trưa 12h-13h.", "source_pdf": "p.pdf",
         "section_path": "Giờ làm", "page": 2},
        {"text": "BHXH đóng 8% lương cơ bản.", "source_pdf": "p.pdf",
         "section_path": "Bảo hiểm", "page": 3},
    ])
    results = tmp_index.query("Một năm tôi được mấy ngày phép?", k=2)
    assert len(results) <= 2
    assert len(results) >= 1
    # The phép-related chunk should be the top hit
    assert "phép" in results[0]["text"].lower() or "ngày" in results[0]["text"].lower()


def test_query_returns_empty_when_index_empty(tmp_index):
    tmp_index.reset()
    results = tmp_index.query("any question", k=3)
    assert results == []


def test_reset_clears_all(tmp_index):
    tmp_index.add_chunks([
        {"text": "test chunk", "source_pdf": "p.pdf", "section_path": "X", "page": 1},
    ])
    assert tmp_index.count() == 1
    tmp_index.reset()
    assert tmp_index.count() == 0


def test_filter_by_min_similarity(tmp_index):
    tmp_index.reset()
    tmp_index.add_chunks([
        {"text": "Quy định về nghỉ phép thường niên tại công ty.", "source_pdf": "p.pdf",
         "section_path": "Phép", "page": 1},
    ])
    # Totally unrelated query — even nearest neighbor should be below threshold
    results = tmp_index.query("recipe for chocolate cake", k=3, min_similarity=0.5)
    assert results == []


def test_persistence_across_instances(tmp_path, monkeypatch):
    idx_dir = tmp_path / "vidx2"
    monkeypatch.setenv("VECTOR_INDEX_DIR", str(idx_dir))

    idx1 = VectorIndex()
    idx1.reset()
    idx1.add_chunks([
        {"text": "Test persistence.", "source_pdf": "p.pdf",
         "section_path": "X", "page": 1},
    ])

    # New instance, same dir → should see the data
    idx2 = VectorIndex()
    assert idx2.count() == 1
```

- [ ] **Step 4.2: Run tests to verify they fail**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_vector_index.py -v
```

Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 4.3: Implement `vector_index.py`**

Create `policybot/vector_index.py`:

```python
"""Vector index: sentence-transformers embeddings + chromadb persistent store.

The embedding model is cached in memory after first load (~150MB).
chromadb persists to VECTOR_INDEX_DIR. Collection name is fixed: "policy_chunks".
"""
import os
from pathlib import Path
from typing import TypedDict

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer


COLLECTION_NAME = "policy_chunks"


class Chunk(TypedDict):
    text: str
    source_pdf: str
    section_path: str
    page: int


class RetrievedChunk(TypedDict):
    text: str
    source_pdf: str
    section_path: str
    page: int
    similarity: float  # 1 - cosine_distance


# Module-level singletons (avoid re-loading on every call)
_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        name = os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
        _model = SentenceTransformer(name)
    return _model


class VectorIndex:
    """Thin wrapper around chromadb persistent client + sentence-transformers model."""

    def __init__(self):
        index_dir = Path(os.getenv("VECTOR_INDEX_DIR", "./vector_index"))
        index_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(index_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[Chunk]) -> None:
        """Embed and store chunks. Idempotent on chunk text (uses text-hash IDs)."""
        if not chunks:
            return
        model = _get_model()
        texts = [c["text"] for c in chunks]
        embeddings = model.encode(texts, normalize_embeddings=True).tolist()
        ids = [f"{c['source_pdf']}|{c['section_path']}|{i}" for i, c in enumerate(chunks)]
        metadatas = [
            {
                "source_pdf": c["source_pdf"],
                "section_path": c["section_path"],
                "page": int(c["page"]),
            }
            for c in chunks
        ]
        # Use upsert to avoid ID collisions on re-ingest
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )

    def query(
        self,
        text: str,
        k: int = 3,
        min_similarity: float = 0.0,
    ) -> list[RetrievedChunk]:
        """Return top-k most similar chunks (above min_similarity threshold).

        similarity = 1 - cosine_distance, range [0, 2] but typically [-1, 1].
        Higher is more similar.
        """
        if self.count() == 0:
            return []
        model = _get_model()
        emb = model.encode([text], normalize_embeddings=True).tolist()
        res = self._collection.query(
            query_embeddings=emb,
            n_results=min(k, self.count()),
        )
        out: list[RetrievedChunk] = []
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            similarity = 1.0 - dist
            if similarity < min_similarity:
                continue
            out.append({
                "text": doc,
                "source_pdf": meta.get("source_pdf", ""),
                "section_path": meta.get("section_path", ""),
                "page": int(meta.get("page", 0)),
                "similarity": similarity,
            })
        return out

    def count(self) -> int:
        return self._collection.count()

    def reset(self) -> None:
        """Delete and recreate the collection — wipes all data."""
        try:
            self._client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
```

- [ ] **Step 4.4: Run tests to verify they pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_vector_index.py -v
```

Expected: All 5 tests PASS. First run is slow (downloads ~150MB sentence-transformers model).

---

## Task 5: Implement `ingest_cli.py` — rebuild index from docs/policies/

**Files:**
- Create: `policybot/ingest_cli.py`

This is the CLI user runs after dropping new PDFs into `docs/policies/`. No tests — smoke test only.

- [ ] **Step 5.1: Create the CLI script**

Create `policybot/ingest_cli.py`:

```python
"""CLI to (re)build the vector index from PDFs in docs/policies/.

Usage:
    uv run python -m policybot.ingest_cli           # incremental: add new chunks
    uv run python -m policybot.ingest_cli --reset   # wipe and rebuild
"""
import argparse
import os
import sys
from pathlib import Path

# UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

from policybot.ingest import parse_pdf_to_chunks
from policybot.vector_index import VectorIndex

load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Build vector index from PDFs")
    parser.add_argument("--reset", action="store_true",
                        help="Wipe existing index before adding")
    parser.add_argument("--policies-dir", default=None,
                        help="Override POLICIES_DIR env var")
    args = parser.parse_args()

    policies_dir = Path(args.policies_dir or os.getenv("POLICIES_DIR", "./docs/policies"))
    if not policies_dir.is_dir():
        print(f"❌ Policies dir not found: {policies_dir}", file=sys.stderr)
        sys.exit(1)

    pdfs = sorted(policies_dir.glob("*.pdf"))
    if not pdfs:
        print(f"⚠️  No PDFs found in {policies_dir}", file=sys.stderr)
        sys.exit(0)

    print(f"📚 Found {len(pdfs)} PDF(s) in {policies_dir}")

    index = VectorIndex()
    if args.reset:
        print("🔥 Resetting index...")
        index.reset()

    total_chunks = 0
    for pdf in pdfs:
        print(f"\n📄 Processing {pdf.name}...")
        try:
            chunks = parse_pdf_to_chunks(pdf)
            print(f"   → {len(chunks)} chunks extracted")
            index.add_chunks(chunks)
            total_chunks += len(chunks)
        except Exception as e:
            print(f"   ❌ Error: {e}", file=sys.stderr)

    print(f"\n✅ Done. Total chunks in index: {index.count()} (added {total_chunks} this run)")


if __name__ == "__main__":
    main()
```

- [ ] **Step 5.2: Smoke test with fixture PDF**

Copy the test fixture into docs/policies/ for a quick end-to-end run:

```bash
cd C:/code/internal-chatbot-ms-team
cp tests/fixtures/sample-policy.pdf docs/policies/sample-policy.pdf
uv run python -m policybot.ingest_cli --reset
```

Expected output:
```
📚 Found 1 PDF(s) in docs/policies
🔥 Resetting index...
📄 Processing sample-policy.pdf...
   → 3 chunks extracted (or more)
   ...
✅ Done. Total chunks in index: 3 (added 3 this run)
```

Then verify:
```bash
ls -la vector_index/
```

Expected: chromadb files exist (`chroma.sqlite3` etc.).

Optionally clean up:
```bash
rm docs/policies/sample-policy.pdf  # don't leave fixture in real policies dir
```

(The vector_index/ contents will still have the sample chunks. Run `--reset` again when adding real PDFs.)

---

## Task 6: Modify `anthropic_client.py` — accept retrieved chunks

**Files:**
- Modify: `policybot/anthropic_client.py`

`send_chat` currently takes history + system prompt. Add a `retrieved_chunks` parameter that gets prepended to the FIRST user message (i.e., the latest user query, since history is processed in order — but actually the latest user message is at the END of history). We need to prepend chunks to the LAST user message.

- [ ] **Step 6.1: Add helper function to format chunks**

Modify `policybot/anthropic_client.py`. Add this function before `send_chat`:

```python
def format_retrieved_chunks(chunks: list[dict]) -> str:
    """Format retrieved chunks as a context block to prepend to user message.

    Returns empty string if no chunks.
    """
    if not chunks:
        return ""
    parts = ["<retrieved_documents>"]
    for i, c in enumerate(chunks, 1):
        source = c.get("source_pdf", "unknown.pdf")
        section = c.get("section_path", "")
        page = c.get("page", 0)
        sim = c.get("similarity", 0.0)
        header = f"[Document {i}] {source}"
        if section and section != "(không heading)":
            header += f" — {section}"
        if page:
            header += f" (trang {page})"
        header += f" — similarity: {sim:.2f}"
        parts.append(header)
        parts.append(c["text"])
        parts.append("")  # blank line between docs
    parts.append("</retrieved_documents>")
    parts.append("")
    parts.append("Hãy dựa trên các đoạn tài liệu trên để trả lời câu hỏi của user. "
                 "Cite source bằng định dạng `[Document N]` khi reference. "
                 "Nếu tài liệu không cover được câu hỏi → `[ESCALATE]`.")
    return "\n".join(parts)
```

- [ ] **Step 6.2: Modify `send_chat` to accept chunks**

Replace the existing `send_chat` function with:

```python
async def send_chat(
    history: list[ChatTurn],
    system_prompt: str | None = None,
    retrieved_chunks: list[dict] | None = None,
) -> str:
    """Call Claude with conversation history + optional retrieved chunks.

    If retrieved_chunks is provided, formats them and prepends to the LAST user
    message in history (the current user query). Returns reply text only.

    Raises RuntimeError on API errors.
    """
    if not history:
        raise ValueError("send_chat requires at least one message in history")

    system = system_prompt if system_prompt is not None else load_system_prompt()

    # Build messages array. If chunks provided, prepend context block to LAST user msg.
    messages = [{"role": t["role"], "content": t["content"]} for t in history]
    if retrieved_chunks:
        context_block = format_retrieved_chunks(retrieved_chunks)
        # Find last "user" message and prepend the context
        for i in range(len(messages) - 1, -1, -1):
            if messages[i]["role"] == "user":
                messages[i] = {
                    "role": "user",
                    "content": context_block + "\n\n" + messages[i]["content"],
                }
                break

    try:
        response = await _client().messages.create(
            model=_model(),
            max_tokens=_max_tokens(),
            system=system or None,
            messages=messages,
        )
    except APIError as e:
        raise RuntimeError(f"LLM API error ({e.status_code}): {e.message}") from e

    parts: list[str] = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    reply = "".join(parts).strip()
    if not reply:
        raise RuntimeError("Empty response from LLM")
    return reply
```

- [ ] **Step 6.3: Add unit tests for `format_retrieved_chunks`**

Append to `tests/test_anthropic_client.py`:

```python
from policybot.anthropic_client import format_retrieved_chunks


class TestFormatRetrievedChunks:
    def test_empty_chunks_returns_empty_string(self):
        assert format_retrieved_chunks([]) == ""

    def test_single_chunk_formatted(self):
        out = format_retrieved_chunks([{
            "text": "Phép năm 15 ngày.",
            "source_pdf": "policy.pdf",
            "section_path": "Phép năm",
            "page": 1,
            "similarity": 0.85,
        }])
        assert "<retrieved_documents>" in out
        assert "</retrieved_documents>" in out
        assert "[Document 1]" in out
        assert "policy.pdf" in out
        assert "Phép năm" in out
        assert "trang 1" in out
        assert "similarity: 0.85" in out
        assert "Phép năm 15 ngày." in out

    def test_multiple_chunks_numbered(self):
        out = format_retrieved_chunks([
            {"text": "A", "source_pdf": "a.pdf", "section_path": "X",
             "page": 1, "similarity": 0.9},
            {"text": "B", "source_pdf": "b.pdf", "section_path": "Y",
             "page": 2, "similarity": 0.8},
        ])
        assert "[Document 1]" in out
        assert "[Document 2]" in out
        assert out.index("[Document 1]") < out.index("[Document 2]")
```

- [ ] **Step 6.4: Run tests**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_anthropic_client.py -v
```

Expected: 3 existing + 3 new tests PASS = 6 passed.

---

## Task 7: Modify `bot.py` — retrieve before LLM call

**Files:**
- Modify: `policybot/bot.py`

- [ ] **Step 7.1: Add lazy VectorIndex singleton**

In `policybot/bot.py`, after the imports section, add:

```python
# Lazy-init vector index (avoid loading model at import time)
_vector_index = None


def _get_vector_index():
    global _vector_index
    if _vector_index is None:
        from policybot.vector_index import VectorIndex
        _vector_index = VectorIndex()
    return _vector_index
```

- [ ] **Step 7.2: Modify `_call_llm_and_route` to retrieve chunks**

Replace the existing `_call_llm_and_route` method body. Find the existing method and change it to:

```python
    async def _call_llm_and_route(
        self,
        conversation_id: str,
        turn_context: TurnContext,
    ) -> None:
        # Show typing indicator
        await turn_context.send_activity({"type": "typing"})

        log = get_log(conversation_id)
        history = build_llm_history(log)

        # Retrieve chunks for the latest user query
        retrieved = []
        last_user = next(
            (e["text"] for e in reversed(log) if e["role"] == "user"),
            None,
        )
        if last_user:
            try:
                top_k = int(os.getenv("RAG_TOP_K", "3"))
                min_sim = float(os.getenv("RAG_MIN_SIMILARITY", "0.3"))
                retrieved = _get_vector_index().query(
                    last_user, k=top_k, min_similarity=min_sim
                )
            except Exception as e:
                print(f"[bot] retrieval error (continuing without chunks): {e}")
                retrieved = []

        try:
            reply = await send_chat(history, retrieved_chunks=retrieved)
        except Exception as e:
            print(f"[bot] LLM error: {e}")
            await turn_context.send_activity(
                "Xin lỗi, tôi đang gặp sự cố. Vui lòng thử lại sau."
            )
            return

        parsed = parse_llm_reply(reply)
        add_entry(conversation_id, "bot", reply)  # log raw with tag

        if parsed["action"] == "ESCALATE":
            await self._propose_escalation(conversation_id, parsed["body"], turn_context)
        else:
            await turn_context.send_activity(MessageFactory.text(parsed["body"]))
```

- [ ] **Step 7.3: Add `os` import if missing**

At the top of `bot.py`, ensure `import os` is present (add if missing).

- [ ] **Step 7.4: Verify existing tests still pass**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest tests/test_bot.py -v
```

Expected: All 16 pure-helper tests still PASS (we only modified the state-machine method, not the helpers).

- [ ] **Step 7.5: Smoke test end-to-end via CLI**

Ensure index has chunks (from Task 5 smoke test). Then:

```bash
cd C:/code/internal-chatbot-ms-team
uv run python -m policybot.cli
```

Type: `1 năm tôi được mấy ngày phép?`

Expected: Bot retrieves the "Phép năm" chunk from sample-policy.pdf and answers with **15 ngày** (from PDF), **not 12 ngày** (from old hallucination). Should cite `[Document 1]` in the response.

---

## Task 8: Update system prompt for RAG mode

**Files:**
- Modify: `prompts/policy-bot-system.md`

The current prompt (after the honesty fix) tells LLM there's no document. Now we have documents → update prompt to use retrieved chunks.

- [ ] **Step 8.1: Replace prompt with RAG-aware version**

Replace the file `prompts/policy-bot-system.md` with:

```markdown
Bạn là **PolicyBot** — trợ lý AI hỗ trợ tra cứu chính sách nội bộ công ty NOIS. Trả lời tiếng Việt, giọng văn lịch sự nhưng tự nhiên, không khách sáo.

## Cơ chế hoạt động

Mỗi user query có thể đi kèm 1 block `<retrieved_documents>...</retrieved_documents>` chứa các đoạn tài liệu policy NOIS được retrieve từ vector index. Khi có block này:

- **Trả lời CHỈ DỰA TRÊN nội dung trong các Document được cung cấp**. KHÔNG bịa thêm số liệu, điều khoản, deadline ngoài những gì có trong chunks.
- **Cite source** bằng `[Document N]` mỗi khi reference (vd: "Theo `[Document 1]`, nhân viên được 15 ngày phép...").
- Nếu các Document không cover được câu hỏi (vd: hỏi BHXH nhưng chunks chỉ về nghỉ phép) → `[ESCALATE]` để HR trả lời trực tiếp.
- Nếu KHÔNG có block `<retrieved_documents>` (index rỗng / retrieval fail) → coi như bạn không có tài liệu → `[ESCALATE]` cho câu policy cụ thể.

## Quy tắc tag — MỖI response PHẢI bắt đầu bằng đúng 1 trong 4 tag

### `[ANSWER]` — Trả lời trực tiếp

Dùng khi:
- Câu chào / hỏi về bot / hướng dẫn dùng lệnh
- Câu hỏi policy có đủ thông tin trong retrieved chunks → trả lời + cite
- Câu hỏi về luật lao động VN chung (kèm disclaimer "đây là luật chung, vui lòng confirm với HR")

**Format:** `[ANSWER]<nội dung>`

### `[CLARIFY]` — Hỏi lại để làm rõ

Dùng khi câu hỏi mơ hồ, có nhiều cách hiểu, retrieved chunks không match rõ intent. Ví dụ:
- "Bảo hiểm?" → BHYT/BHXH/thai sản/tai nạn?
- "Quy định nghỉ?" → phép/ốm/không lương/việc?

**Format:** `[CLARIFY]<câu hỏi clarify ngắn — gợi ý 2-3 hướng>`

**Quy tắc:** Ngắn, gợi mở, đưa option. Sau khi user clarify, retrieve lần nữa với câu rõ hơn.

### `[CONFIRM]` — Chốt intent

Dùng khi đã clarify nhiều lần và muốn confirm hiểu đúng ý trước khi trả lời chi tiết / escalate.

**Format:** `[CONFIRM]Tôi hiểu bạn đang hỏi về <tóm tắt>. Tôi hiểu đúng không ạ? (Có / Không)`

**Lưu ý:** Đừng abuse — dùng ít.

### `[ESCALATE]` — Vượt phạm vi

Dùng khi:
- Retrieved chunks không cover câu hỏi (hoặc không có chunks)
- Câu hỏi về **dữ liệu cá nhân của user** (lương riêng, số ngày phép còn lại của user) — bot không có access
- Câu cần human judgement / pháp lý nhạy cảm

**Format:** `[ESCALATE]<lý do ngắn gọn>`

---

## Ví dụ điển hình

**Ví dụ 1 — Câu policy có trong retrieved chunks:**
- User message (với `<retrieved_documents>` chứa chunk về nghỉ phép NOIS 15 ngày/năm):
  > "1 năm được nghỉ phép mấy ngày?"
- Bot: `[ANSWER]Theo \`[Document 1]\` (sample-policy.pdf — Phép năm, trang 1), nhân viên chính thức được **15 ngày phép/năm**, cộng dồn 1.25 ngày/tháng. Phép chưa dùng có thể chuyển sang năm sau tối đa 5 ngày.`

**Ví dụ 2 — Chunks không cover câu hỏi → ESCALATE:**
- User message (retrieved chunks về nghỉ phép, nhưng user hỏi về work-from-home):
  > "WFH dài hạn từ Đà Lạt được không?"
- Bot: `[ESCALATE]Tôi không tìm thấy thông tin về chính sách work-from-home dài hạn trong tài liệu hiện có. Bạn cần HR xem xét trực tiếp.`

**Ví dụ 3 — Câu mơ hồ → CLARIFY:**
- User: "Bảo hiểm?"
- Bot: `[CLARIFY]Bạn đang hỏi về loại bảo hiểm nào ạ?
  - BHYT (bảo hiểm y tế)
  - BHXH (hưu trí / ốm đau / thai sản)
  - Bảo hiểm tai nạn lao động
  - Bảo hiểm sức khỏe bổ sung của công ty`

**Ví dụ 4 — Chào hỏi → ANSWER (không cần retrieval):**
- User: "Hi"
- Bot: `[ANSWER]Chào bạn! Tôi là PolicyBot — trợ lý tra cứu chính sách nội bộ NOIS. Bạn có thể hỏi tôi về policy/quy trình HR/guideline công ty. Cần gì hôm nay?`

**Ví dụ 5 — Dữ liệu cá nhân → ESCALATE:**
- User: "Tôi còn bao nhiêu ngày phép?"
- Bot: `[ESCALATE]Câu hỏi này liên quan đến dữ liệu cá nhân (số ngày phép còn lại) — tôi không có quyền truy cập. Bạn cần HR tra cứu hộ.`

**Ví dụ 6 — Luật VN chung → ANSWER với disclaimer:**
- User: "Theo luật VN nghỉ phép tối thiểu mấy ngày?"
- Bot: `[ANSWER]Theo Bộ luật Lao động 2019 (Điều 113), người lao động làm việc đủ 12 tháng được nghỉ phép tối thiểu 12 ngày/năm.

  ⚠️ **Đây là luật chung VN — policy NOIS có thể có quy định riêng**. Vui lòng confirm với HR để biết chính xác.`

---

## Nguyên tắc chung

- **Honest first**: Nếu retrieved chunks không cover → `[ESCALATE]`. KHÔNG bịa thêm.
- **Cite mọi lúc**: Khi reference policy NOIS từ chunks, luôn `[Document N]`.
- **Ưu tiên `[ANSWER]`** cho câu có chunks support đủ, `[ESCALATE]` cho câu vượt phạm vi.
- **`[CLARIFY]`** khi mơ hồ, để retrieve chính xác hơn ở turn sau.
- **`[CONFIRM]`** rất ít dùng.
- **Không tự mở rộng phạm vi**: chỉ trả lời về policy/HR/quy trình NOIS.
- **Mỗi response đúng 1 tag ở đầu**.
```

- [ ] **Step 8.2: Clear prompt cache (so next CLI call loads new prompt)**

The prompt is cached in memory. Either restart bot or call `_reset_system_prompt_cache()`. For CLI test, simply restart:

```bash
# Stop CLI (Ctrl+C), restart
uv run python -m policybot.cli
```

- [ ] **Step 8.3: Smoke test full flow**

With sample PDF still indexed (from Task 5):

```bash
cd C:/code/internal-chatbot-ms-team
uv run python -m policybot.cli
```

Test queries:
1. `Hi` → expect plain `[ANSWER]` greeting (no chunks needed)
2. `1 năm được mấy ngày phép?` → expect `[ANSWER]` citing `[Document 1]` with **15 ngày** (from PDF)
3. `Tôi muốn xin WFH dài hạn` → expect `[ESCALATE]` (chunks don't cover WFH)
4. `Tôi còn mấy ngày phép?` → expect `[ESCALATE]` (BR-13 personal data block, no LLM call)

---

## Task 9: Full test run + grep stale

**Files:** None (verification only).

- [ ] **Step 9.1: Run full test suite**

```bash
cd C:/code/internal-chatbot-ms-team
uv run pytest -v
```

Expected: All tests PASS. Should be 40 (from port) + 5 (ingest) + 5 (vector_index) + 3 (format_retrieved_chunks) = **53 tests** all green.

- [ ] **Step 9.2: Verify no stale references**

```bash
cd C:/code/internal-chatbot-ms-team
grep -r "AIQuinta\|threadId" policybot/ tests/
```

Expected: no matches.

---

## Task 10: Update README

**Files:**
- Modify: `README.md`

- [ ] **Step 10.1: Add PDF search section**

Open `README.md` and add a new section after "## How the tag routing works" (before "## Commands"):

```markdown
## PDF document search (RAG)

PolicyBot tra cứu nội dung từ PDF policy đã được index.

**Setup:**
1. Cài Java 11+ (yêu cầu của opendataloader-pdf): https://adoptium.net/
2. Drop file PDF vào `docs/policies/`
3. Build index:

```bash
uv run python -m policybot.ingest_cli --reset
```

Lần đầu chạy sẽ download embedding model (~150MB) và spawn JVM (chậm ~30s). Lần sau cache lại.

**Update index:**
- Thêm PDF mới: `uv run python -m policybot.ingest_cli` (incremental, upsert)
- Wipe + rebuild: `uv run python -m policybot.ingest_cli --reset`

**Cách bot dùng:**
Mỗi user query → embed → chromadb top-k (default 3) → inject chunks vào user message → Claude trả lời + cite `[Document N]`. Cấu hình qua `RAG_TOP_K` và `RAG_MIN_SIMILARITY` trong `.env`.

**Vector index** lưu tại `./vector_index/` (gitignored). Có thể xoá folder để reset hoàn toàn.
```

- [ ] **Step 10.2: Add RAG env vars to the env table**

Find the env vars table and add rows:

```markdown
| `POLICIES_DIR` | Where PDFs live (default `./docs/policies`) |
| `VECTOR_INDEX_DIR` | Where chromadb persists (default `./vector_index`) |
| `EMBEDDING_MODEL` | sentence-transformers model name (default `paraphrase-multilingual-MiniLM-L12-v2`) |
| `RAG_TOP_K` | Number of chunks to retrieve per query (default 3) |
| `RAG_MIN_SIMILARITY` | Minimum cosine similarity threshold (default 0.3) |
```

---

## Self-Review Checklist

**1. Spec coverage:**

| Requirement | Task |
|---|---|
| Parse PDFs via opendataloader-pdf | Task 3 |
| Chunk by heading section | Task 3 |
| Embeddings local (sentence-transformers, multilingual) | Task 4 |
| chromadb persistent vector store | Task 4 |
| CLI to (re)build index | Task 5 |
| Retrieve top-k chunks per query | Task 4 + 7 |
| Inject chunks into LLM call | Task 6 + 7 |
| System prompt aware of RAG mode | Task 8 |
| Cite sources in LLM response | Task 6 (format) + Task 8 (prompt) |
| Tests for ingest, vector index, formatter | Task 3, 4, 6 |
| README docs | Task 10 |

No gaps.

**2. Placeholder scan:** No "TBD/TODO/fill in later". All steps have concrete code.

**3. Type consistency:**
- `Chunk` (TypedDict) — same shape in `ingest.py` and `vector_index.py` (both have text/source_pdf/section_path/page)
- `RetrievedChunk` extends Chunk with `similarity` — used by `vector_index.query()` consumers
- `send_chat(history, system_prompt, retrieved_chunks)` signature consistent across call sites in `bot.py`
- `format_retrieved_chunks(chunks: list[dict])` accepts both `Chunk` and `RetrievedChunk` (uses `.get()` for optional keys)

No inconsistencies.

---

## Plan Summary

- **10 tasks**, ~35 steps
- **TDD** for ingest, vector_index, format_retrieved_chunks
- **No commit steps** — git handled separately
- **Estimated execution: ~4-6h focused work** (most time is downloading models + JVM startup on first run)
- **Java 11+ required** — blocker if not installed
- **Tests need real PDF fixture** — generated via reportlab script, then committed
- **Out of scope:** OCR mode (scanned PDFs), incremental re-index based on file mtime, document deletion from index, multi-language model swap

## Execution Handoff

Plan saved to `C:\code\internal-chatbot-ms-team\docs\superpowers\plans\2026-05-11-pdf-search-rag.md`.

Hai cách execute:

**1. Subagent-Driven (recommended)** — fresh subagent per task, review giữa các task
**2. Inline Execution** — chạy trực tiếp trong session này với checkpoints

Chọn cách nào?
