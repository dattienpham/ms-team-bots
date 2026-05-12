"""Temp script to inspect sample-policy.pdf structure."""
import json, tempfile
from pathlib import Path
import opendataloader_pdf

with tempfile.TemporaryDirectory() as d:
    opendataloader_pdf.convert(
        input_path=["tests/fixtures/sample-policy.pdf"],
        output_dir=d,
        format="json",
    )
    files = list(Path(d).glob("**/*.json"))
    data = json.loads(files[0].read_text(encoding="utf-8"))

with open("fixture_tree.txt", "w", encoding="utf-8") as f:
    def walk(node, indent=0):
        if isinstance(node, dict):
            t = node.get("type", "?")
            c = (node.get("content") or "")[:60]
            p = node.get("page number", "")
            lvl = node.get("heading level", "")
            kids = node.get("kids", [])
            f.write("  " * indent + f"[{t}] {c!r} p={p} lvl={lvl} kids={len(kids)}\n")
            for k in kids:
                walk(k, indent + 1)
        elif isinstance(node, list):
            for item in node:
                walk(item, indent)
    walk(data)

print("DONE: see fixture_tree.txt")
