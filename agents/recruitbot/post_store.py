"""JSONL-backed post log for tracking drafted LinkedIn posts (FR-10)."""
import json
import os
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path


@dataclass
class PostRecord:
    post_id: str
    job_id: str
    title: str
    created_at: str  # ISO 8601
    status: str      # "draft"
    char_count: int


def _store_dir() -> Path:
    return Path(os.getenv("POST_STORE_DIR", "./data/posts"))


def log_post(record: PostRecord) -> None:
    d = _store_dir()
    d.mkdir(parents=True, exist_ok=True)
    date_str = record.created_at[:10]
    file_path = d / f"posts-{date_str}.jsonl"
    line = json.dumps(asdict(record), ensure_ascii=False) + "\n"
    with file_path.open("a", encoding="utf-8") as f:
        f.write(line)


def get_posts_for_date(target_date: date) -> list[PostRecord]:
    file_path = _store_dir() / f"posts-{target_date.isoformat()}.jsonl"
    if not file_path.exists():
        return []
    records: list[PostRecord] = []
    with file_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(PostRecord(**json.loads(line)))
            except (json.JSONDecodeError, TypeError):
                pass
    return records
