"""Extract plain text from uploaded files (PDF, Word, UTF-8 text)."""
import io

import pdfplumber


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Return plain text from PDF, .docx, or UTF-8 text bytes.

    Raises ValueError for unrecognised or undecodable formats.
    """
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return _from_pdf(file_bytes)
    if lower.endswith(".docx"):
        return _from_docx(file_bytes)
    if lower.endswith(".doc"):
        raise ValueError(f"Legacy .doc format not supported, please convert to .docx: {filename}")
    try:
        text = file_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        raise ValueError(f"Unsupported file format: {filename}")
    if "\x00" in text:
        raise ValueError(f"Unsupported file format: {filename}")
    return text


def _from_pdf(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages = [page.extract_text() or "" for page in pdf.pages]
    return "\n".join(pages).strip()


def _from_docx(data: bytes) -> str:
    import docx as python_docx
    doc = python_docx.Document(io.BytesIO(data))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
