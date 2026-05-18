"""LinkedIn post drafting from JD text."""
import json
import os
import re
from dataclasses import dataclass, field

from agents.recruitbot.compliance_checker import ComplianceError, check_compliance
from shared.anthropic_client import send_chat


@dataclass
class LinkedInPost:
    body: str
    hashtags: list[str] = field(default_factory=list)

    @property
    def char_count(self) -> int:
        return len(self.body)


@dataclass
class PostingSlot:
    day: str
    time_slot: str
    reason: str


@dataclass
class PostDraftResult:
    posts: list[LinkedInPost]
    schedule: list[PostingSlot]


RECOMMENDED_SCHEDULE = [
    PostingSlot("Thứ 3", "08:00–09:00", "Đầu tuần, user check LinkedIn trước giờ làm"),
    PostingSlot("Thứ 4", "12:00–13:00", "Giờ nghỉ trưa, engagement cao"),
    PostingSlot("Thứ 5", "17:00–18:00", "Cuối ngày làm việc, traffic cao nhất tuần"),
]

_MAX_POSTS = 5


def _load_system_prompt() -> str:
    path = os.getenv("RECRUIT_POST_SYSTEM_PROMPT_FILE", "prompts/recruit-post-system.md")
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return (
            "Bạn là chuyên gia viết content tuyển dụng LinkedIn cho NOIS. "
            "Trả về JSON array các bài đăng: [{\"body\": \"...\", \"hashtags\": [...]}]"
        )


def _parse_posts_from_json(raw: str) -> list[LinkedInPost]:
    """Parse LLM JSON array output into list of LinkedInPost."""
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()
    data = json.loads(cleaned)
    posts = []
    for item in data:
        if not item.get("body", "").strip():
            continue
        posts.append(LinkedInPost(body=item["body"], hashtags=item.get("hashtags", [])))
    return posts


async def generate_posts(jd_text: str, count: int = 1) -> PostDraftResult:
    """Generate LinkedIn posts from JD text.

    Raises ValueError if jd_text is empty.
    """
    if not jd_text or not jd_text.strip():
        raise ValueError("JD text is empty")
    violations = check_compliance(jd_text)
    if violations:
        raise ComplianceError(violations)
    count = max(1, min(count, _MAX_POSTS))

    user_msg = f"Tạo {count} bài đăng LinkedIn cho JD sau:\n\n{jd_text}"
    raw = await send_chat(
        [{"role": "user", "content": user_msg}],
        system_prompt=_load_system_prompt(),
    )
    posts = _parse_posts_from_json(raw)[:count]
    schedule = [RECOMMENDED_SCHEDULE[i % len(RECOMMENDED_SCHEDULE)] for i in range(len(posts))]
    return PostDraftResult(posts=posts, schedule=schedule)
