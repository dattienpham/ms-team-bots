"""Debug tool: query the vector index directly and print retrieved chunks.

Usage:
    uv run python -m policybot.search_cli "chính sách thi chứng chỉ microsoft"
    uv run python -m policybot.search_cli "câu hỏi" --k 10 --min-sim 0.0
"""
import argparse
import os
import sys

# UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

from policybot.vector_index import VectorIndex

load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Query vector index and print retrieved chunks")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--k", type=int, default=int(os.getenv("RAG_TOP_K", "3")),
                        help="Number of chunks to retrieve (default from RAG_TOP_K env or 3)")
    parser.add_argument("--min-sim", type=float, default=0.0,
                        help="Minimum similarity (default 0.0 to see all)")
    args = parser.parse_args()

    index = VectorIndex()
    total = index.count()
    print(f"📚 Total chunks in index: {total}\n")

    if total == 0:
        print("⚠️  Index empty. Run: uv run python -m policybot.ingest_cli --reset")
        sys.exit(0)

    results = index.query(args.query, k=args.k, min_similarity=args.min_sim)
    print(f"🔍 Query: {args.query!r}")
    print(f"📊 Returned {len(results)} chunks (k={args.k}, min_sim={args.min_sim})\n")

    for i, c in enumerate(results, 1):
        print(f"--- [Document {i}] similarity: {c['similarity']:.3f} ---")
        print(f"Source: {c['source_pdf']}")
        print(f"Section: {c['section_path']}")
        print(f"Page: {c['page']}")
        print(f"Text:\n{c['text']}\n")


if __name__ == "__main__":
    main()
