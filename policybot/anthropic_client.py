"""Anthropic LLM client wrapper for PolicyBot.

Sends conversation history to Claude via custom proxy
(ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN). System prompt loaded
once from prompts/policy-bot-system.md and cached.
"""
import os
from pathlib import Path
from typing import TypedDict

from anthropic import AsyncAnthropic, APIError


class ChatTurn(TypedDict):
    role: str  # "user" | "assistant"
    content: str


def _timeout_seconds() -> float:
    try:
        return max(1.0, int(os.getenv("ANTHROPIC_TIMEOUT_MS", "30000")) / 1000.0)
    except ValueError:
        return 30.0


def _max_tokens() -> int:
    try:
        v = int(os.getenv("LLM_MAX_TOKENS", "4096"))
        return v if v > 0 else 4096
    except ValueError:
        return 4096


def _model() -> str:
    return os.getenv("ANTHROPIC_DEFAULT_SONNET_MODEL") or "claude-sonnet-4-6"


def _prompt_file() -> Path:
    custom = os.getenv("POLICY_BOT_SYSTEM_PROMPT_FILE")
    if custom:
        return Path(custom)
    return Path(__file__).resolve().parent.parent / "prompts" / "policy-bot-system.md"


def _client() -> AsyncAnthropic:
    return AsyncAnthropic(
        base_url=os.getenv("ANTHROPIC_BASE_URL") or None,
        auth_token=os.getenv("ANTHROPIC_AUTH_TOKEN") or None,
        api_key=os.getenv("ANTHROPIC_API_KEY") or "placeholder",
        timeout=_timeout_seconds(),
    )


# System prompt cache
_cached_system_prompt: str | None = None


def load_system_prompt() -> str:
    """Load and cache the system prompt. Returns '' if file missing."""
    global _cached_system_prompt
    if _cached_system_prompt is not None:
        return _cached_system_prompt
    try:
        _cached_system_prompt = _prompt_file().read_text(encoding="utf-8")
    except (FileNotFoundError, OSError) as e:
        print(f"[anthropic_client] Failed to load system prompt: {e}")
        _cached_system_prompt = ""
    return _cached_system_prompt


def _reset_system_prompt_cache() -> None:
    """Test helper — reset the cached prompt."""
    global _cached_system_prompt
    _cached_system_prompt = None


def format_retrieved_chunks(chunks: list[dict]) -> str:
    """Format retrieved chunks as a context block to prepend to user message.

    Returns empty string if no chunks.
    """
    if not chunks:
        return ""
    parts = ["<retrieved_documents>"]
    for i, c in enumerate(chunks, 1):
        source = c.get("source_pdf", "unknown.pdf")
        section = c.get("section_path", "")
        page = c.get("page", 0)
        sim = c.get("similarity", 0.0)
        header = f"[Document {i}] {source}"
        if section and section != "(không heading)":
            header += f" — {section}"
        if page:
            header += f" (trang {page})"
        header += f" — similarity: {sim:.2f}"
        parts.append(header)
        parts.append(c["text"])
        parts.append("")  # blank line between docs
    parts.append("</retrieved_documents>")
    parts.append("")
    parts.append("Hãy dựa trên các đoạn tài liệu trên để trả lời câu hỏi của user. "
                 "Cite source bằng định dạng `[Document N]` khi reference. "
                 "Nếu tài liệu không cover được câu hỏi → `[ESCALATE]`.")
    return "\n".join(parts)


async def send_chat(
    history: list[ChatTurn],
    system_prompt: str | None = None,
    retrieved_chunks: list[dict] | None = None,
) -> str:
    """Call Claude with conversation history + optional retrieved chunks.

    If retrieved_chunks is provided, formats them and prepends to the LAST user
    message in history (the current user query). Returns reply text only.

    Raises RuntimeError on API errors.
    """
    if not history:
        raise ValueError("send_chat requires at least one message in history")

    system = system_prompt if system_prompt is not None else load_system_prompt()

    # Build messages array. If chunks provided, prepend context block to LAST user msg.
    messages = [{"role": t["role"], "content": t["content"]} for t in history]
    if retrieved_chunks:
        context_block = format_retrieved_chunks(retrieved_chunks)
        # Find last "user" message and prepend the context
        for i in range(len(messages) - 1, -1, -1):
            if messages[i]["role"] == "user":
                messages[i] = {
                    "role": "user",
                    "content": context_block + "\n\n" + messages[i]["content"],
                }
                break

    try:
        response = await _client().messages.create(
            model=_model(),
            max_tokens=_max_tokens(),
            system=system or None,
            messages=messages,
        )
    except APIError as e:
        raise RuntimeError(f"LLM API error ({e.status_code}): {e.message}") from e

    parts: list[str] = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    reply = "".join(parts).strip()
    if not reply:
        raise RuntimeError("Empty response from LLM")
    return reply
