"""Verify that an existing deployment picks up a redesigned economy.

Simulates a database seeded with the *old* case prices, then boots the app
and checks that the cases were replaced with the new TON prices while user
balances survived.
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_reseed.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")

from sqlalchemy import select  # noqa: E402

from bot.core.db.models import Case, User  # noqa: E402
from bot.core.db.session import SessionLocal, init_db  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def main() -> None:
    print("=== 1. Fresh boot seeds the new economy ===")
    await init_db()
    async with SessionLocal() as s:
        cases = list(await s.scalars(select(Case).order_by(Case.sort_order)))
        prices = {c.slug: c.price for c in cases}
    check("7 cases seeded", len(cases) == 7, str(len(cases)))
    check("free case is free", prices.get("free") == 0, str(prices.get("free")))
    check("case-1 costs 1 TON", prices.get("case-1") == 1, str(prices.get("case-1")))
    check("case-10 costs 10 TON", prices.get("case-10") == 10, str(prices.get("case-10")))
    check("legend costs 15 TON", prices.get("case-15") == 15, str(prices.get("case-15")))
    check("cheap cases added", prices.get("case-2") == 2 and prices.get("case-3") == 3)

    print("\n=== 2. Simulate the OLD deployment state ===")
    async with SessionLocal() as s:
        user = User(
            telegram_id=999,
            username="old",
            first_name="Old",
            balance=42.5,
            referral_code="OLDCODE",
        )
        s.add(user)
        await s.flush()
        for c in await s.scalars(select(Case)):
            c.price = 1000.0          # old inflated prices
            c.description = "old"
        # wipe the stamp so the next boot reseeds
        from bot.core.db.models import Setting
        for row in await s.scalars(select(Setting)):
            await s.delete(row)
        await s.commit()
    async with SessionLocal() as s:
        old_prices = {c.slug: c.price for c in await s.scalars(select(Case))}
    check("old prices in place", old_prices.get("case-1") == 1000, str(old_prices.get("case-1")))

    print("\n=== 3. Boot again -> reseeds ===")
    await init_db()
    async with SessionLocal() as s:
        cases = list(await s.scalars(select(Case).order_by(Case.sort_order)))
        new_prices = {c.slug: c.price for c in cases}
        users = list(await s.scalars(select(User)))
    check("prices restored to TON", new_prices.get("case-1") == 1, str(new_prices.get("case-1")))
    check("legend price restored", new_prices.get("case-15") == 15, str(new_prices.get("case-15")))
    check("descriptions restored", all(c.description and c.description != "old" for c in cases))
    check("user balance survived", len(users) == 1 and users[0].balance == 42.5,
          str([u.balance for u in users]))

    print("\n=== 4. Boot a third time -> no duplicate reseed ===")
    await init_db()
    async with SessionLocal() as s:
        cases = list(await s.scalars(select(Case)))
        items = sum(len(c.items) for c in cases)
    check("no duplicate cases", len(cases) == 7, str(len(cases)))
    check("no duplicate items", items == 42, str(items))

    # The SQLite handle may still be open on Windows, so cleanup is best-effort.
    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {4 + 8 - len(FAILED)}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
