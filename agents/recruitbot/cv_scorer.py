"""Score a CV against a JD using LLM. Returns structured ScoringResult."""
import json
import os
import re
from dataclasses import dataclass, field
from typing import Literal

from shared.anthropic_client import send_chat

WEIGHTS: dict[str, float] = {
    "experience": 0.30,
    "hard_skills": 0.30,
    "education": 0.15,
    "language": 0.10,
    "culture": 0.15,
}

Classification = Literal["Phù hợp", "Cần xem xét", "Không phù hợp"]


@dataclass
class CriterionScore:
    score: float
    reasoning: str


@dataclass
class ScoringResult:
    candidate_name: str
    candidate_email: str
    candidate_phone: str
    years_experience: float
    level: str
    scores: dict[str, CriterionScore]
    total_score: float
    classification: Classification
    summary: str
    salary_suggestion: str = ""
    salary_reasoning: str = ""
    red_flags: list[str] = field(default_factory=list)


def _classify(total: float) -> Classification:
    if total >= 75:
        return "Phù hợp"
    if total >= 50:
        return "Cần xem xét"
    return "Không phù hợp"


def compute_total(scores: dict[str, CriterionScore]) -> float:
    return sum(scores[k].score * WEIGHTS[k] for k in WEIGHTS if k in scores) * 10


def _load_system_prompt() -> str:
    path = os.getenv("RECRUIT_SCORING_SYSTEM_PROMPT_FILE", "prompts/recruit-scoring-system.md")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return ""


def _parse_scoring_json(raw: str) -> dict:
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    return json.loads(cleaned)


async def score_cv(cv_text: str, jd_text: str) -> ScoringResult:
    if not cv_text or not cv_text.strip():
        raise ValueError("CV text is empty")
    if not jd_text or not jd_text.strip():
        raise ValueError("JD text is empty")

    user_msg = f"JD:\n{jd_text}\n\n---\n\nCV:\n{cv_text}"
    raw = await send_chat(
        [{"role": "user", "content": user_msg}],
        system_prompt=_load_system_prompt(),
    )
    data = _parse_scoring_json(raw)

    scores: dict[str, CriterionScore] = {}
    for k in WEIGHTS:
        s = data.get("scores", {}).get(k, {})
        scores[k] = CriterionScore(
            score=float(s.get("score", 0)),
            reasoning=s.get("reasoning", ""),
        )

    total = round(compute_total(scores), 1)
    classification = _classify(total)

    return ScoringResult(
        candidate_name=data.get("candidate_name", ""),
        candidate_email=data.get("candidate_email", ""),
        candidate_phone=data.get("candidate_phone", ""),
        years_experience=float(data.get("years_experience", 0)),
        level=data.get("level", ""),
        scores=scores,
        total_score=total,
        classification=classification,
        summary=data.get("summary", ""),
        salary_suggestion=data.get("salary_suggestion", "") if classification == "Phù hợp" else "",
        salary_reasoning=data.get("salary_reasoning", "") if classification == "Phù hợp" else "",
        red_flags=data.get("red_flags", []),
    )
