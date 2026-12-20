"""Tests for the bot command filters.

The important part is that every command actually matches the text a player
sends.  A ``CommandStart(deep_link=True)`` filter silently rejects a plain
``/start`` ("Deep-link was missing"), which made the bot ignore the most
common command — so every command filter is exercised here.

Run:  python -m tests.test_handlers
"""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aiogram.types import Chat, Message, User as TgUser  # noqa: E402

from bot.handlers import router  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


class FakeBot:
    """Just enough of a Bot for the command filters to work."""

    id = 1
    username = "test_bot"

    async def me(self):
        return TgUser(id=1, is_bot=True, first_name="Test", username="test_bot")


def make_message(text: str) -> Message:
    return Message(
        message_id=1,
        date=datetime.now(),
        chat=Chat(id=1, type="private"),
        from_user=TgUser(id=1, is_bot=False, first_name="Tester"),
        text=text,
    )


async def filter_accepts(handler_name: str, text: str) -> bool:
    """Does the filter of this handler accept the given text?"""
    message = make_message(text)
    for observer in router.message.handlers:
        if getattr(observer.callback, "__name__", "") != handler_name:
            continue
        for f in observer.filters:
            try:
                result = await f.call(message=message, bot=FakeBot())
            except Exception:
                return False
            return bool(result)
    return False


COMMANDS = [
    ("cmd_start", "/start"),
    ("cmd_start", "/start ref_ABC123"),
    ("cmd_balance", "/balance"),
    ("cmd_cases", "/cases"),
    ("cmd_games", "/games"),
    ("cmd_help", "/help"),
    ("cmd_referral", "/referral"),
    ("cmd_deposit", "/deposit"),
    ("cmd_deposit", "/deposit 5"),
    ("cmd_admin", "/admin"),
    ("cmd_give", "/give 123 5"),
    ("cmd_ban", "/ban 123 spam"),
    ("cmd_promo", "/promo"),
    ("cmd_promo", "/promo WELCOME"),
    ("cmd_promo", "/promo WELCOME 10 100 30"),
    ("cmd_promos", "/promos"),
    ("cmd_promooff", "/promooff WELCOME"),
]


async def main() -> None:
    bot = FakeBot()

    print("=== Commands are recognised ===")
    for handler, cmd in COMMANDS:
        ok = await filter_accepts(handler, cmd)
        check(f"{handler:<14} {cmd:<20}", ok)

    print("\n=== Unknown commands are ignored ===")
    for cmd in ("/nonsense", "просто текст", ""):
        matched = []
        for handler, _ in COMMANDS:
            if await filter_accepts(handler, cmd):
                matched.append(handler)
        check(f"{cmd!r:<22} ignored", not matched, ",".join(matched))

    print("\n=== Handler wiring ===")
    names = [getattr(h.callback, "__name__", "?") for h in router.message.handlers]
    check("no anonymous handlers", all(n and n != "?" for n in names))
    check("pre_checkout registered", len(router.pre_checkout_query.handlers) == 1)
    check("start handler exists", "cmd_start" in names)

    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
