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
    idx = VectorIndex()
    yield idx
    idx.close()  # release Windows file locks before rmtree
    if idx_dir.exists():
        shutil.rmtree(idx_dir, ignore_errors=True)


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
