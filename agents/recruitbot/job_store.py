"""In-memory JD store with optional file-backed persistence."""
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict


class JobRecord(TypedDict):
    job_id: str
    title: str
    jd_text: str
    created_at: str


_jobs: dict[str, JobRecord] = {}


def _store_path() -> Path | None:
    d = os.getenv("JOB_STORE_DIR")
    return Path(d) / "jobs.json" if d else None


def _load_from_file() -> None:
    p = _store_path()
    if not p or not p.exists():
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        _jobs.update({r["job_id"]: r for r in data})
    except (json.JSONDecodeError, KeyError, OSError):
        pass


def _save_to_file() -> None:
    p = _store_path()
    if not p:
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(list(_jobs.values()), ensure_ascii=False, indent=2)
    with tempfile.NamedTemporaryFile(
        "w", dir=p.parent, delete=False, suffix=".tmp", encoding="utf-8"
    ) as f:
        f.write(content)
        tmp = Path(f.name)
    os.replace(tmp, p)


def add_job(job_id: str, title: str, jd_text: str) -> JobRecord:
    record: JobRecord = {
        "job_id": job_id,
        "title": title,
        "jd_text": jd_text,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _jobs[job_id] = record
    _save_to_file()
    return record


def get_job(job_id: str) -> JobRecord | None:
    return _jobs.get(job_id)


def list_jobs() -> list[JobRecord]:
    return list(_jobs.values())


def remove_job(job_id: str) -> bool:
    if job_id not in _jobs:
        return False
    del _jobs[job_id]
    _save_to_file()
    return True


def clear_all() -> None:
    """Test helper — wipe in-memory store."""
    _jobs.clear()


_load_from_file()  # load persisted jobs on module import
