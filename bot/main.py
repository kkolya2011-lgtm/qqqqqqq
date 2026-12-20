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
import httpx  # noqa: E402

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
    with it.  A ``TelegramConflictError`` means another process is polling the
    same token — that is logged loudly, because the fix is to stop the other
    instance, not to retry faster.
    """
    bot = Bot(token=settings.BOT_TOKEN)
    set_bot(bot)
    dp = Dispatcher()
    dp.include_router(router)

    backoff = 3
    conflict_reported = False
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
            if _is_conflict(exc):
                if not conflict_reported:
                    conflict_reported = True
                    log.error(
                        "CONFLICT: another instance is polling bot @%s with the same "
                        "BOT_TOKEN. Messages will keep going to that instance. "
                        "Stop the other deployment (it also owns the bot menu).",
                        settings.BOT_USERNAME,
                    )
                await asyncio.sleep(5)
                continue
            log.warning(
                "Telegram polling failed (%s); retrying in %ss", exc, backoff
            )
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)


def _is_conflict(exc: BaseException) -> bool:
    """True when the failure is Telegram's 'another getUpdates is running'."""
    name = type(exc).__name__
    if "Conflict" in name:
        return True
    text = str(exc).lower()
    return "conflict" in text and "getupdates" in text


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
    tasks.append(asyncio.create_task(_keepalive(), name="keepalive"))
    tasks.append(asyncio.create_task(_auto_payments(), name="auto_payments"))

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


async def _auto_payments() -> None:
    """Watch the wallet and credit TON deposits without an admin pressing a button."""
    from bot.core.services import auto_payments

    try:
        await auto_payments.run_forever()
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # pragma: no cover
        log.error("Auto payment checker crashed: %s", exc)


async def _keepalive() -> None:
    """Keep the host from idling the container out.

    Railway's free tier sleeps a service that sees no traffic, and the next
    request then has to wait for the container to boot again — that is what
    looked like "the bot lags" and "the balance disappeared".

    Two requests are made on every tick:

    * the local health endpoint — proves the web server is alive;
    * the public ``WEBAPP_URL`` — this is the request the host actually
      counts, so the service never looks idle.

    The interval is deliberately well under the host's idle timeout.
    """
    local_url = f"http://127.0.0.1:{settings.PORT}/api/health"
    public_url = (
        f"{settings.WEBAPP_URL.rstrip('/')}/api/health"
        if settings.WEBAPP_URL
        else ""
    )
    interval = max(60, min(settings.KEEPALIVE_SECONDS, 240))
    log.info(
        "Keepalive started (every %ss) local=%s public=%s",
        interval, local_url, public_url or "-",
    )

    async with httpx.AsyncClient(timeout=20) as client:
        while True:
            try:
                await asyncio.sleep(interval)
                for url in (local_url, public_url):
                    if not url:
                        continue
                    try:
                        resp = await client.get(url)
                        if resp.status_code != 200:
                            log.warning(
                                "Keepalive %s -> HTTP %s", url, resp.status_code
                            )
                    except Exception as exc:
                        log.warning("Keepalive %s failed: %s", url, exc)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover
                log.warning("Keepalive loop failed: %s", exc)


if __name__ == "__main__":
    asyncio.run(main())
