"""Tests for file_reader — text extraction from PDF/Word/text bytes."""
import io
import pytest
from agents.recruitbot.file_reader import extract_text


class TestExtractText:
    def test_plain_text_utf8(self):
        data = "Xin chào, đây là JD.".encode("utf-8")
        assert extract_text(data, "jd.txt") == "Xin chào, đây là JD."

    def test_plain_text_stripped(self):
        data = "  hello world  \n".encode("utf-8")
        assert extract_text(data, "note.txt") == "hello world"

    def test_unsupported_format_raises(self):
        with pytest.raises(ValueError, match="Unsupported"):
            extract_text(b"\x00\x01\x02", "binary.exe")

    def test_pdf_extraction(self, tmp_path):
        # Build a minimal PDF using reportlab if available, else skip
        pytest.importorskip("reportlab")
        from reportlab.pdfgen import canvas
        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        c.drawString(100, 750, "Senior Backend Engineer")
        c.save()
        result = extract_text(buf.getvalue(), "jd.pdf")
        assert "Senior Backend Engineer" in result

    def test_docx_extraction(self, tmp_path):
        import docx as python_docx
        doc = python_docx.Document()
        doc.add_paragraph("We are hiring a Python developer.")
        buf = io.BytesIO()
        doc.save(buf)
        result = extract_text(buf.getvalue(), "jd.docx")
        assert "Python developer" in result
