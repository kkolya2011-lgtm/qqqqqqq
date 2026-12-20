"""Tests for the admin mass mailing.

The mailing must never reach the players before the admin confirms it, it
must survive players who blocked the bot, and it must leave a history row.

Run:  python -m tests.test_broadcast
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_broadcast.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "777")

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError  # noqa: E402
from aiogram.types import Chat, Message, User as TgUser  # noqa: E402

from bot.core.db.models import Broadcast  # noqa: E402
from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import broadcast as bc  # noqa: E402
from bot.core.services import economy  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


class FakeBot:
    """Records the sent messages and can fail for chosen chat ids."""

    def __init__(self, blocked: set[int] | None = None) -> None:
        self.sent: list[tuple[int, str]] = []
        self.blocked = blocked or set()

    async def send_message(self, chat_id: int, text: str, **kwargs) -> None:
        if chat_id in self.blocked:
            raise TelegramForbiddenError(
                method=None, message="bot was blocked by the user"
            )
        self.sent.append((chat_id, text))


def make_message(text: str, user_id: int = 777) -> Message:
    return Message(
        message_id=1,
        date=datetime.now(),
        chat=Chat(id=user_id, type="private"),
        from_user=TgUser(id=user_id, is_bot=False, first_name="Admin"),
        text=text,
    )


async def main() -> None:
    await init_db()

    print("\n=== 1. The broadcasts table exists ===")
    async with SessionLocal() as s:
        rows = list((await s.scalars(Broadcast.__table__.select())).all())
        check("broadcasts table created", True, f"{len(rows)} rows")

    print("\n=== 2. Recipients come from the database ===")
    async with SessionLocal() as s:
        await economy.get_or_create_user(s, 1001, "p1", "P1")
        await economy.get_or_create_user(s, 1002, "p2", "P2")
        await economy.get_or_create_user(s, 1003, "p3", "P3")
        await s.commit()

    async with SessionLocal() as s:
        targets = await bc.recipients(s)
        check("three recipients", targets == [1001, 1002, 1003], str(targets))
        count = await bc.recipient_count(s)
        check("recipient count", count == 3, str(count))

    print("\n=== 3. A mailing reaches every player ===")
    bot = FakeBot()
    async with SessionLocal() as s:
        result = await bc.send_broadcast(bot, s, "Привет всем!", delay=0, admin_id=777)
        await s.commit()
    check("total is 3", result.total == 3, str(result.total))
    check("sent is 3", result.sent == 3, str(result.sent))
    check("skipped is 0", result.skipped == 0, str(result.skipped))
    check("three messages sent", len(bot.sent) == 3, str(len(bot.sent)))
    check("text preserved", bot.sent[0][1] == "Привет всем!", bot.sent[0][1])

    print("\n=== 4. Blocked players are skipped, not fatal ===")
    bot2 = FakeBot(blocked={1002})
    async with SessionLocal() as s:
        result2 = await bc.send_broadcast(bot2, s, "Промо", delay=0, admin_id=777)
        await s.commit()
    check("total is 3", result2.total == 3, str(result2.total))
    check("sent is 2", result2.sent == 2, str(result2.sent))
    check("skipped is 1", result2.skipped == 1, str(result2.skipped))
    check("blocked id not messaged", 1002 not in [c for c, _ in bot2.sent])

    print("\n=== 5. The history row is written ===")
    async with SessionLocal() as s:
        rows = await bc.list_broadcasts(s, limit=10)
        check("two broadcasts stored", len(rows) == 2, str(len(rows)))
        newest = rows[0]
        check("newest first", newest.text == "Промо", newest.text)
        check("newest sent count", newest.sent == 2, str(newest.sent))
        check("newest total count", newest.total == 3, str(newest.total))
        check("newest skipped count", newest.skipped == 1, str(newest.skipped))
        check("admin id stored", newest.admin_id == 777, str(newest.admin_id))
        check("created_at set", newest.created_at is not None)

    print("\n=== 6. Empty and too long texts are rejected ===")
    bot3 = FakeBot()
    async with SessionLocal() as s:
        try:
            await bc.send_broadcast(bot3, s, "   ", delay=0)
            check("empty text rejected", False)
        except bc.BroadcastError:
            check("empty text rejected", True)

        try:
            await bc.send_broadcast(bot3, s, "x" * (bc.MAX_TEXT_LENGTH + 1), delay=0)
            check("long text rejected", False)
        except bc.BroadcastError:
            check("long text rejected", True)
    check("nothing sent on errors", len(bot3.sent) == 0)

    print("\n=== 7. The preview shortens long texts ===")
    check("short text kept", bc.preview("Привет") == "Привет")
    long_text = "a" * 500
    p = bc.preview(long_text)
    check("preview truncated", len(p) <= bc.PREVIEW_LENGTH + 1, str(len(p)))
    check("preview ends with ellipsis", p.endswith("…"))

    print("\n=== 7b. The preview escapes HTML so it cannot break ===")
    from bot.handlers import _preview_text

    check(
        "tags are escaped",
        "<b>" not in _preview_text("Привет <b>жирный</b>"),
        _preview_text("Привет <b>жирный</b>"),
    )
    check("ampersand escaped", "&amp;" in _preview_text("A & B"))

    print("\n=== 8. The command filters accept the new commands ===")
    from bot.handlers import router

    async def filter_accepts(handler_name: str, text: str) -> bool:
        message = make_message(text)
        for observer in router.message.handlers:
            if getattr(observer.callback, "__name__", "") != handler_name:
                continue
            for f in observer.filters:
                try:
                    result = await f.call(message=message, bot=None)
                except Exception:
                    return False
                return bool(result)
        return False

    check("cmd_broadcast accepts text", await filter_accepts("cmd_broadcast", "/broadcast Привет всем"))
    check("cmd_broadcasts accepts text", await filter_accepts("cmd_broadcasts", "/broadcasts"))

    names = [getattr(h.callback, "__name__", "?") for h in router.message.handlers]
    check("cmd_broadcast registered", "cmd_broadcast" in names)
    check("cmd_broadcasts registered", "cmd_broadcasts" in names)
    cb_names = [getattr(h.callback, "__name__", "?") for h in router.callback_query.handlers]
    check("send button handler registered", "on_broadcast_send" in cb_names)
    check("cancel button handler registered", "on_broadcast_cancel" in cb_names)

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
