"""Interactive CLI tester for PolicyBot — chat in terminal without Teams.

Usage: uv run python -m policybot.cli
"""
import asyncio
import sys
from typing import Any

# UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from dotenv import load_dotenv

from policybot.bot import PolicyBot

load_dotenv()


class _MockTurnContext:
    """Minimal TurnContext stand-in for CLI use."""

    def __init__(self, conversation_id: str, user_name: str, text: str):
        self.activity = _MockActivity(conversation_id, user_name, text)

    async def send_activity(self, activity: Any) -> None:
        if isinstance(activity, dict):
            if activity.get("type") == "typing":
                return  # ignore typing indicators
            text = activity.get("text", "")
        elif isinstance(activity, str):
            text = activity
        else:
            text = getattr(activity, "text", str(activity))
        print(f"\n🤖 Bot: {text}\n")


class _MockActivity:
    def __init__(self, conversation_id: str, user_name: str, text: str):
        self.text = text
        self.type = "message"
        self.conversation = _MockConv(conversation_id)
        self.from_property = _MockFrom(user_name)
        self.recipient = _MockRecipient()
        self.entities = []  # no @mentions in CLI mode
        self.channel_id = "cli"
        self.service_url = ""


class _MockConv:
    def __init__(self, cid: str):
        self.id = cid


class _MockFrom:
    def __init__(self, name: str):
        self.id = "cli-user"
        self.name = name


class _MockRecipient:
    def __init__(self):
        self.id = "policybot"


async def chat_loop():
    bot = PolicyBot()
    conversation_id = "cli-conv-1"
    user_name = "CLI Tester"
    print("PolicyBot CLI — gõ tin nhắn, Ctrl+C để thoát.\n")

    while True:
        try:
            text = await asyncio.get_event_loop().run_in_executor(
                None, input, "👤 You: "
            )
        except (EOFError, KeyboardInterrupt):
            print("\nThoát.")
            return

        text = text.strip()
        if not text:
            continue

        ctx = _MockTurnContext(conversation_id, user_name, text)
        try:
            await bot.on_message_activity(ctx)  # type: ignore[arg-type]
        except Exception as e:
            print(f"\n❌ ERR: {e}\n", file=sys.stderr)


def main():
    asyncio.run(chat_loop())


if __name__ == "__main__":
    main()
