"""aiohttp server hosting PolicyBot — listens at /api/messages."""
import asyncio
import os
import sys
import traceback

# Ensure UTF-8 console output on Windows (avoid cp1252 UnicodeEncodeError on Vietnamese)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from aiohttp import web
from botbuilder.core import (
    BotFrameworkAdapter,
    BotFrameworkAdapterSettings,
    TurnContext,
)
from botbuilder.schema import Activity
from dotenv import load_dotenv

from policybot.bot import PolicyBot
from policybot.conversation_log import sweep_expired

load_dotenv()


def _create_adapter() -> BotFrameworkAdapter:
    settings = BotFrameworkAdapterSettings(
        app_id=os.getenv("MICROSOFT_APP_ID", ""),
        app_password=os.getenv("MICROSOFT_APP_PASSWORD", ""),
        channel_auth_tenant=os.getenv("MICROSOFT_APP_TENANT_ID") or None,
    )
    adapter = BotFrameworkAdapter(settings)

    async def on_error(context: TurnContext, error: Exception):
        print(f"[on_turn_error] {error}", file=sys.stderr)
        traceback.print_exc()
        try:
            await context.send_activity("Đã xảy ra lỗi. Vui lòng thử lại sau.")
        except Exception:
            pass

    adapter.on_turn_error = on_error
    return adapter


ADAPTER = _create_adapter()
BOT = PolicyBot()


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
    return web.json_response({"status": "ok"})


async def _sweeper_task():
    """Run conversation log sweep every hour."""
    while True:
        await asyncio.sleep(60 * 60)
        try:
            sweep_expired()
        except Exception as e:
            print(f"[sweeper] error: {e}")


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_post("/api/messages", messages_handler)
    app.router.add_get("/health", health_handler)

    async def start_bg(app: web.Application):
        app["sweeper"] = asyncio.create_task(_sweeper_task())

    async def stop_bg(app: web.Application):
        app["sweeper"].cancel()
        try:
            await app["sweeper"]
        except asyncio.CancelledError:
            pass

    app.on_startup.append(start_bg)
    app.on_cleanup.append(stop_bg)
    return app


def main():
    port = int(os.getenv("PORT", "3978"))
    print(f"PolicyBot đang chạy tại port {port}")
    web.run_app(create_app(), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
