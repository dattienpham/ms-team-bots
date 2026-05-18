"""JSONL-backed candidate record store."""
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path


@dataclass
class CandidateRecord:
    candidate_id: str
    job_id: str
    candidate_name: str
    candidate_email: str
    candidate_phone: str
    total_score: float
    classification: str
    summary: str
    salary_suggestion: str
    scoring_detail: dict
    source: str
    received_at: str  # ISO 8601
    cv_filename: str
    hr_overridden: bool = False
    override_classification: str = ""
    override_reason: str = ""
    red_flags: list = field(default_factory=list)


def _store_dir() -> Path:
    return Path(os.getenv("CANDIDATE_STORE_DIR", "./data/candidates"))


def save_candidate(record: CandidateRecord) -> None:
    d = _store_dir()
    d.mkdir(parents=True, exist_ok=True)
    date_str = record.received_at[:10]
    file_path = d / f"candidates-{date_str}.jsonl"
    line = json.dumps(asdict(record), ensure_ascii=False) + "\n"
    with file_path.open("a", encoding="utf-8") as f:
        f.write(line)


def get_candidates_for_date(target_date: date) -> list[CandidateRecord]:
    file_path = _store_dir() / f"candidates-{target_date.isoformat()}.jsonl"
    if not file_path.exists():
        return []
    records: list[CandidateRecord] = []
    with file_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(CandidateRecord(**json.loads(line)))
            except (json.JSONDecodeError, TypeError):
                pass
    return records


def find_duplicate(candidate_email: str, days: int = 180) -> CandidateRecord | None:
    """Return most recent record for email within `days` days, or None."""
    needle = candidate_email.strip().lower()
    today = date.today()
    for i in range(days):
        for rec in get_candidates_for_date(today - timedelta(days=i)):
            if rec.candidate_email.strip().lower() == needle:
                return rec
    return None


def get_candidate_by_id(candidate_id: str, days: int = 30) -> CandidateRecord | None:
    """Scan recent JSONL files for a record matching candidate_id."""
    today = date.today()
    for i in range(days):
        for rec in get_candidates_for_date(today - timedelta(days=i)):
            if rec.candidate_id == candidate_id:
                return rec
    return None


def update_candidate_override(
    candidate_id: str,
    new_classification: str,
    reason: str,
    days: int = 30,
) -> CandidateRecord | None:
    """Rewrite the JSONL line for a candidate with override fields. Returns updated record or None."""
    today = date.today()
    for i in range(days):
        target_date = today - timedelta(days=i)
        file_path = _store_dir() / f"candidates-{target_date.isoformat()}.jsonl"
        if not file_path.exists():
            continue
        lines = file_path.read_text(encoding="utf-8").splitlines(keepends=True)
        new_lines = []
        updated: CandidateRecord | None = None
        for line in lines:
            stripped = line.strip()
            if not stripped:
                new_lines.append(line)
                continue
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError:
                new_lines.append(line)
                continue
            if data.get("candidate_id") == candidate_id:
                data["hr_overridden"] = True
                data["override_classification"] = new_classification
                data["override_reason"] = reason
                new_lines.append(json.dumps(data, ensure_ascii=False) + "\n")
                try:
                    updated = CandidateRecord(**data)
                except TypeError:
                    pass
            else:
                new_lines.append(line)
        if updated is not None:
            content = "".join(new_lines)
            with tempfile.NamedTemporaryFile(
                "w", dir=file_path.parent, delete=False, suffix=".tmp", encoding="utf-8"
            ) as f:
                f.write(content)
                tmp = Path(f.name)
            os.replace(tmp, file_path)
            return updated
    return None
