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
