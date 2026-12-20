"""Integration test for the promo Telegram commands.

The filter test (``tests.test_handlers``) only checks that the commands are
recognised.  Here the handlers themselves are executed against a real
database, so the admin flow (create / list / disable) and the player flow
(redeem) are verified end to end.

Run:  python -m tests.test_promo_handlers
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_promo_handlers.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ["ADMIN_IDS"] = "777"

from aiogram.types import Chat, Message, User as TgUser  # noqa: E402

from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import economy  # noqa: E402
from bot.handlers import cmd_promo, cmd_promooff, cmd_promos  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    # The Windows console may be cp1251 and cannot print emoji, so the detail
    # is stripped down to ASCII-safe text before it is printed.
    safe = detail.encode("ascii", "replace").decode("ascii")
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{safe}]" if safe else ""))
    if not ok:
        FAILED.append(name)


class FakeMessage(Message):
    """A Message that records the replies instead of calling Telegram."""

    replies: list[str] = []

    async def answer(self, text: str, **kwargs) -> Message:  # type: ignore[override]
        FakeMessage.replies.append(text)
        return self


def make_message(text: str, user_id: int) -> FakeMessage:
    FakeMessage.replies = []
    return FakeMessage(
        message_id=1,
        date=datetime.now(),
        chat=Chat(id=user_id, type="private"),
        from_user=TgUser(id=user_id, is_bot=False, first_name="Tester"),
        text=text,
    )


async def main() -> None:
    await init_db()

    admin_id = 777
    player_id = 555

    print("\n=== Admin creates a promo code ===")
    msg = make_message("/promo WELCOME 10 100 30", admin_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("admin got a reply", bool(reply), reply[:60])
    check("reply confirms the code", "WELCOME" in reply, reply[:80])
    check("reply shows the amount", "10" in reply, reply[:80])
    check("reply shows the limit", "100" in reply, reply[:80])
    check("reply is HTML", "<b>" in reply, reply[:80])

    print("\n=== The code really landed in the database ===")
    async with SessionLocal() as s:
        from bot.core.db.models import PromoCode
        from sqlalchemy import select

        promo = await s.scalar(select(PromoCode).where(PromoCode.code == "WELCOME"))
        check("code exists", promo is not None)
        check("amount stored", promo is not None and promo.amount == 10.0)
        check("limit stored", promo is not None and promo.max_uses == 100)
        check("expires later", promo is not None and promo.expires_at is not None)

    print("\n=== A duplicate code is reported ===")
    msg = make_message("/promo WELCOME 5", admin_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("duplicate reported", "уже существует" in reply, reply[:80])
    check("duplicate marked as an error", reply.startswith("❌"), reply[:40])

    print("\n=== Bad arguments are reported ===")
    msg = make_message("/promo BAD 0", admin_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("zero amount rejected", "больше нуля" in reply, reply[:80])

    msg = make_message("/promo BAD abc", admin_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("non-numeric amount rejected", "Неверная сумма" in reply, reply[:80])

    msg = make_message("/promo BAD 5 notanumber", admin_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("non-numeric limit rejected", "Неверный лимит" in reply, reply[:80])

    msg = make_message("/promo", admin_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("missing arguments show the format", "Формат" in reply, reply[:80])

    print("\n=== /promos lists the active codes ===")
    msg = make_message("/promos", admin_id)
    await cmd_promos(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("list is not empty", bool(reply), reply[:60])
    check("list shows the code", "WELCOME" in reply, reply[:120])
    check("list shows the usage", "0/100" in reply, reply[:120])

    print("\n=== A player without access is rejected ===")
    msg = make_message("/promos", player_id)
    await cmd_promos(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("no access for a player", "Нет доступа" in reply, reply[:60])

    msg = make_message("/promooff WELCOME", player_id)
    await cmd_promooff(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("no access for a player", "Нет доступа" in reply, reply[:60])

    print("\n=== A player redeems the code ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, player_id, "player", "Player")
        await s.commit()
        before = user.balance

    msg = make_message("/promo WELCOME", player_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("player got a reply", bool(reply), reply[:60])
    check("reply confirms the credit", "активирован" in reply, reply[:120])
    check("reply shows the amount", "10" in reply, reply[:120])

    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, player_id)
        check(
            "balance grew by the promo amount",
            abs(user.balance - (before + 10.0)) < 1e-6,
            f"{before}->{user.balance}",
        )

    print("\n=== The player cannot redeem it twice ===")
    msg = make_message("/promo WELCOME", player_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("second redemption refused", reply.startswith("❌"), reply[:80])
    check("error is in Russian", "уже использовали" in reply, reply[:80])

    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, player_id)
        check(
            "balance did not change",
            abs(user.balance - (before + 10.0)) < 1e-6,
            str(user.balance),
        )

    print("\n=== An unknown code is reported ===")
    msg = make_message("/promo NOSUCHCODE", player_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("unknown code refused", reply.startswith("❌"), reply[:80])
    check("error mentions not found", "не найден" in reply, reply[:80])

    print("\n=== /promooff switches the code off ===")
    msg = make_message("/promooff WELCOME", admin_id)
    await cmd_promooff(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("reply confirms", "выключен" in reply, reply[:80])

    msg = make_message("/promo WELCOME", player_id)
    await cmd_promo(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("disabled code refused", reply.startswith("❌"), reply[:80])

    print("\n=== /promooff on an unknown code ===")
    msg = make_message("/promooff NOSUCHCODE", admin_id)
    await cmd_promooff(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("unknown code reported", "не найден" in reply, reply[:80])

    print("\n=== /promooff without arguments ===")
    msg = make_message("/promooff", admin_id)
    await cmd_promooff(msg)
    reply = FakeMessage.replies[-1] if FakeMessage.replies else ""
    check("format is shown", "Формат" in reply, reply[:80])

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    if FAILED:
        for name in FAILED:
            print(f"    - {name}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
