"""PDF ingestion: parse PDFs with opendataloader-pdf, chunk by heading section.

opendataloader-pdf provides heading structure but drops table/list content.
pdfplumber fills in page text for any page where tables/lists were dropped.
"""
import json
import re
import tempfile
from pathlib import Path
from typing import TypedDict

import opendataloader_pdf


class Chunk(TypedDict):
    text: str
    source_pdf: str
    section_path: str
    page: int


MAX_CHUNK_CHARS = 2000


def parse_pdf_to_chunks(pdf_path: Path) -> list[Chunk]:
    """Parse one PDF and return list of section-based chunks."""
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("pdfplumber is required: uv add pdfplumber")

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
        json_files = list(Path(tmpdir).glob("**/*.json"))
        if not json_files:
            raise RuntimeError(f"opendataloader produced no JSON output for {pdf_path}")
        data = json.loads(json_files[0].read_text(encoding="utf-8"))

    # Find pages whose table/list content was dropped by opendataloader
    elements = _flatten_elements(data)
    pages_needing_fallback: set[int] = set()
    for el in elements:
        el_type = (el.get("type") or "").lower()
        content = (el.get("content") or "").strip()
        if el_type in ("table", "list") and not content:
            page_raw = el.get("page number") or el.get("page")
            if page_raw:
                pages_needing_fallback.add(int(page_raw))

    # Extract full page text via pdfplumber for those pages
    page_texts: dict[int, str] = {}
    if pages_needing_fallback:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num in pages_needing_fallback:
                if page_num <= len(pdf.pages):
                    page = pdf.pages[page_num - 1]
                    parts: list[str] = []
                    # Extract tables as structured rows first
                    for tbl in (page.extract_tables() or []):
                        rows = []
                        for row in tbl:
                            cells = [str(c or "").strip() for c in row if c and str(c).strip()]
                            if cells:
                                rows.append(" | ".join(cells))
                        if rows:
                            parts.append("\n".join(rows))
                    # Fallback: full page text (includes table text + lists)
                    raw = page.extract_text() or ""
                    if raw.strip():
                        parts.append(raw.strip())
                    if parts:
                        page_texts[page_num] = "\n\n".join(parts)

    return _chunks_from_json(data, source_name, page_texts)


def _chunks_from_json(
    data: dict,
    source_pdf: str,
    page_texts: dict[int, str] | None = None,
) -> list[Chunk]:
    """Walk opendataloader JSON tree and produce chunks.

    page_texts: pdfplumber fallback text keyed by page number.
    Injected when a [table] or [list] element has no content.
    """
    if page_texts is None:
        page_texts = {}

    elements = _flatten_elements(data)

    chunks: list[Chunk] = []
    heading_stack: list[tuple[int, str]] = []
    current_text_parts: list[str] = []
    current_page = 1
    already_injected_pages: set[int] = set()

    def _flush():
        nonlocal current_text_parts
        if not current_text_parts:
            return
        text = "\n\n".join(p for p in current_text_parts if p.strip())
        if len(text.strip()) < 10:
            current_text_parts = []
            return
        section_path = " > ".join(t for _, t in heading_stack) or "(khong heading)"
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
        page_raw = el.get("page number") or el.get("page")
        page = int(page_raw) if page_raw else current_page
        content = (el.get("content") or "").strip()

        if not content:
            # Inject pdfplumber text for pages whose table/list content was dropped
            if (
                el_type in ("table", "list")
                and page in page_texts
                and page not in already_injected_pages
            ):
                already_injected_pages.add(page)
                current_text_parts.append(page_texts[page])
                current_page = page
            continue

        if "heading" in el_type or "title" in el_type:
            _flush()
            level = int(el.get("heading level") or el.get("level") or 1)
            heading_stack[:] = [h for h in heading_stack if h[0] < level]
            heading_stack.append((level, content))
            current_page = page
        else:
            current_text_parts.append(content)
            current_page = page

    _flush()
    return chunks


def _flatten_elements(node) -> list[dict]:
    """Walk opendataloader tree depth-first via 'kids' arrays. Return content elements in doc order.

    Skips [header] and [footer] nodes entirely — their repeated page headings
    (e.g. 'NOIS Common Template Revision 1.2') would otherwise override real section headings.
    """
    out: list[dict] = []
    if isinstance(node, dict):
        node_type = (node.get("type") or "").lower()
        if node_type in ("header", "footer"):
            return out  # drop page headers/footers and all their children
        if node.get("content") or node_type in ("heading", "paragraph", "list", "table"):
            out.append(node)
        kids = node.get("kids")
        if isinstance(kids, list):
            for k in kids:
                out.extend(_flatten_elements(k))
    elif isinstance(node, list):
        for item in node:
            out.extend(_flatten_elements(item))
    return out


def _split_long(text: str, max_chars: int) -> list[str]:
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
    final: list[str] = []
    for piece in pieces:
        while len(piece) > max_chars:
            final.append(piece[:max_chars])
            piece = piece[max_chars:]
        final.append(piece)
    return final
