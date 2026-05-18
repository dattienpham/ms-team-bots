"""aiohttp server hosting RepairBot — listens at /api/messages."""
import os
import sys
import traceback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from aiohttp import web
from botbuilder.core import BotFrameworkAdapter, BotFrameworkAdapterSettings, TurnContext
from botbuilder.schema import Activity
from dotenv import load_dotenv

from agents.repairbot.bot import RepairBot

load_dotenv()

ADAPTER = BotFrameworkAdapter(BotFrameworkAdapterSettings(
    app_id=os.getenv("REPAIRBOT_APP_ID", os.getenv("MICROSOFT_APP_ID", "")),
    app_password=os.getenv("REPAIRBOT_APP_PASSWORD", os.getenv("MICROSOFT_APP_PASSWORD", "")),
))
BOT = RepairBot()


async def messages_handler(req: web.Request) -> web.Response:
    if "application/json" not in (req.headers.get("Content-Type") or ""):
        return web.Response(status=415)
    body = await req.json()
    activity = Activity().deserialize(body)
    auth_header = req.headers.get("Authorization", "")
    response = await ADAPTER.process_activity(activity, auth_header, BOT.on_turn)
    if response:
        return web.json_response(data=response.body, status=response.status)
    return web.Response(status=201)


async def health_handler(req: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "bot": "repairbot"})


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_post("/api/messages", messages_handler)
    app.router.add_get("/health", health_handler)
    return app


def main():
    port = int(os.getenv("REPAIRBOT_PORT", "3979"))
    print(f"RepairBot đang chạy tại port {port}")
    web.run_app(create_app(), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
