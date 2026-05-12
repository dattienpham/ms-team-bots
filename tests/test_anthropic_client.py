"""Tests for system prompt loader (no live API calls)."""
import os
from pathlib import Path
import pytest
from policybot.anthropic_client import (
    load_system_prompt,
    _reset_system_prompt_cache,
)


@pytest.fixture(autouse=True)
def reset_cache():
    _reset_system_prompt_cache()
    yield
    _reset_system_prompt_cache()


def test_loads_prompt_from_env_path(tmp_path, monkeypatch):
    f = tmp_path / "test-prompt.md"
    f.write_text("test system prompt content", encoding="utf-8")
    monkeypatch.setenv("POLICY_BOT_SYSTEM_PROMPT_FILE", str(f))
    assert load_system_prompt() == "test system prompt content"


def test_returns_empty_when_file_missing(monkeypatch):
    monkeypatch.setenv("POLICY_BOT_SYSTEM_PROMPT_FILE", "/nonexistent/path.md")
    assert load_system_prompt() == ""


def test_caches_after_first_load(tmp_path, monkeypatch):
    f = tmp_path / "p.md"
    f.write_text("first", encoding="utf-8")
    monkeypatch.setenv("POLICY_BOT_SYSTEM_PROMPT_FILE", str(f))
    assert load_system_prompt() == "first"
    f.write_text("changed", encoding="utf-8")
    assert load_system_prompt() == "first"  # cached
    _reset_system_prompt_cache()
    assert load_system_prompt() == "changed"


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
