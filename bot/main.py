"""Entry point: runs the aiogram bot and the FastAPI web app together."""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

# make sure the project root is importable when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aiogram import Bot, Dispatcher  # noqa: E402

from bot.app import app  # noqa: E402
from bot.core.config import settings  # noqa: E402
from bot.core.db.session import init_db  # noqa: E402
from bot.handlers import router, set_bot, set_bot_commands  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
log = logging.getLogger("casino")


async def start_bot() -> None:
    """Start polling for Telegram updates.

    Retries on transient network errors and never takes the web server down
    with it.
    """
    bot = Bot(token=settings.BOT_TOKEN)
    set_bot(bot)
    dp = Dispatcher()
    dp.include_router(router)

    backoff = 3
    while True:
        try:
            await set_bot_commands(bot)
            log.info("Bot commands registered, starting polling...")
            backoff = 3
            await dp.start_polling(
                bot, allowed_updates=dp.resolve_used_update_types()
            )
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # network / auth problems
            log.warning(
                "Telegram polling failed (%s); retrying in %ss", exc, backoff
            )
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


async def main() -> None:
    await init_db()
    log.info("DB initialised")

    if not settings.BOT_TOKEN:
        log.warning("BOT_TOKEN is empty — Telegram bot will not start")

    import uvicorn

    config = uvicorn.Config(
        app,
        host=settings.HOST,
        port=settings.PORT,
        log_level="info",
        access_log=True,
    )
    server = uvicorn.Server(config)

    tasks = [asyncio.create_task(server.serve(), name="web")]
    if settings.BOT_TOKEN:
        tasks.append(asyncio.create_task(start_bot(), name="bot"))

    try:
        # The web server must stay up even if the Telegram side fails, so the
        # bot task is supervised separately instead of cancelling everything.
        done, pending = await asyncio.wait(
            [asyncio.create_task(_supervise(t)) for t in tasks],
            return_when=asyncio.FIRST_EXCEPTION,
        )
        for task in done:
            exc = task.exception()
            if exc:
                log.error("Task failed: %s", exc)
    except (KeyboardInterrupt, SystemExit):
        log.info("Shutting down...")
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _supervise(task: asyncio.Task) -> None:
    """Wrap a task so it never raises into asyncio.wait."""
    try:
        await task
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # pragma: no cover
        log.error("Background task %s crashed: %s", task.get_name(), exc)


if __name__ == "__main__":
    asyncio.run(main())
