"""CLI to (re)build the vector index from PDFs in docs/policies/.

Usage:
    uv run python -m policybot.ingest_cli           # incremental: add new chunks
    uv run python -m policybot.ingest_cli --reset   # wipe and rebuild
    uv run python -m policybot.ingest_cli --inspect # dump raw opendataloader JSON tree
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

# UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

from policybot.ingest import parse_pdf_to_chunks
from policybot.vector_index import VectorIndex

load_dotenv()


def _print_tree(node, indent=0, max_depth=8):
    """Print opendataloader JSON tree with type/content/kids info for diagnosis."""
    if indent > max_depth * 2:
        print("  " * indent + "[...]")
        return
    prefix = "  " * indent
    if isinstance(node, dict):
        node_type = node.get("type", "?")
        content = node.get("content", "")
        page = node.get("page number") or node.get("page", "")
        level = node.get("heading level") or node.get("level", "")
        content_preview = ""
        if isinstance(content, str) and content.strip():
            content_preview = f" | content={content.strip()[:80]!r}"
        elif isinstance(content, (list, dict)):
            content_preview = f" | content={type(content).__name__}"
        page_info = f" | page={page}" if page else ""
        level_info = f" | level={level}" if level else ""
        kids = node.get("kids", [])
        kids_info = f" | kids=[{len(kids)}]" if isinstance(kids, list) else ""
        print(f"{prefix}[{node_type}]{content_preview}{page_info}{level_info}{kids_info}")
        if isinstance(kids, list):
            for k in kids:
                _print_tree(k, indent + 1, max_depth)
    elif isinstance(node, list):
        for i, item in enumerate(node):
            print(f"{prefix}[list item {i}]")
            _print_tree(item, indent + 1, max_depth)


def main():
    parser = argparse.ArgumentParser(description="Build vector index from PDFs")
    parser.add_argument("--reset", action="store_true",
                        help="Wipe existing index before adding")
    parser.add_argument("--policies-dir", default=None,
                        help="Override POLICIES_DIR env var")
    parser.add_argument("--inspect", action="store_true",
                        help="Dump raw opendataloader JSON tree for all PDFs (do not index)")
    parser.add_argument("--chunks", action="store_true",
                        help="Print parsed chunks (do not index)")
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

    if args.inspect:
        import opendataloader_pdf
        for pdf in pdfs:
            print(f"\n{'='*60}")
            print(f"📄 {pdf.name} — raw JSON tree")
            print('='*60)
            with tempfile.TemporaryDirectory() as tmpdir:
                opendataloader_pdf.convert(
                    input_path=[str(pdf)],
                    output_dir=tmpdir,
                    format="json",
                )
                json_files = list(Path(tmpdir).glob("**/*.json"))
                if not json_files:
                    print("   ❌ No JSON output produced")
                    continue
                data = json.loads(json_files[0].read_text(encoding="utf-8"))
            _print_tree(data)
        return

    if args.chunks:
        for pdf in pdfs:
            print(f"\n{'='*60}")
            print(f"📄 {pdf.name} — parsed chunks")
            print('='*60)
            try:
                chunks = parse_pdf_to_chunks(pdf)
                print(f"   → {len(chunks)} chunks")
                for i, c in enumerate(chunks, 1):
                    print(f"\n  [{i}] section={c['section_path']} page={c['page']}")
                    print(f"      {c['text'][:200]!r}")
            except Exception as e:
                print(f"   ❌ Error: {e}", file=sys.stderr)
        return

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
