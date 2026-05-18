"""aiohttp server hosting RecruitBot — listens at /api/messages."""
import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_log = logging.getLogger("recruitbot")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from aiohttp import web
from botbuilder.core import BotFrameworkAdapter, BotFrameworkAdapterSettings, TurnContext
from botbuilder.schema import Activity
from dotenv import load_dotenv

from agents.recruitbot.bot import RecruitBot

load_dotenv()

_APP_ID = os.getenv("RECRUITBOT_APP_ID", os.getenv("MICROSOFT_APP_ID", ""))
_APP_PASSWORD = os.getenv("RECRUITBOT_APP_PASSWORD", os.getenv("MICROSOFT_APP_PASSWORD", ""))

ADAPTER = BotFrameworkAdapter(BotFrameworkAdapterSettings(
    app_id=_APP_ID,
    app_password=_APP_PASSWORD,
))


async def _on_error(context, error: Exception):
    _log.exception("turn error: %s", type(error).__name__)


ADAPTER.on_turn_error = _on_error
BOT = RecruitBot()

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_DIGEST_HOUR = 8  # 08:00 Vietnam time


async def messages_handler(req: web.Request) -> web.Response:
    if "application/json" not in (req.headers.get("Content-Type") or ""):
        return web.Response(status=415)
    auth_header = req.headers.get("Authorization", "")
    try:
        response = await ADAPTER.process_activity(req, auth_header, BOT.on_turn)
    except Exception as e:
        _log.exception("process_activity error: %s", type(e).__name__)
        return web.Response(status=500, text="Internal server error")
    if response:
        return web.json_response(data=response.body, status=response.status)
    return web.Response(status=201)


async def health_handler(req: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "bot": "recruitbot"})


def _seconds_until_next_digest() -> float:
    """Seconds from now until next 08:00 VN time."""
    now = datetime.now(_VN_TZ)
    target = now.replace(hour=_DIGEST_HOUR, minute=0, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def _daily_digest_loop() -> None:
    """Fire daily digest at 08:00 Vietnam time."""
    while True:
        wait = _seconds_until_next_digest()
        print(f"[digest] next digest in {wait/3600:.1f}h")
        await asyncio.sleep(wait)
        try:
            await BOT.send_daily_digest(ADAPTER, _APP_ID)
            print("[digest] sent")
        except Exception as e:
            print(f"[digest] error: {e}")


async def on_startup(app: web.Application) -> None:
    asyncio.create_task(_daily_digest_loop())


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_post("/api/messages", messages_handler)
    app.router.add_get("/health", health_handler)
    app.on_startup.append(on_startup)
    return app


def main():
    port = int(os.getenv("RECRUITBOT_PORT", "3980"))
    print(f"RecruitBot đang chạy tại port {port}")
    web.run_app(create_app(), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
