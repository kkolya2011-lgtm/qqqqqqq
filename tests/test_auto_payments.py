"""Tests for the automatic payment verification.

The TON watcher matches an incoming transfer to a pending deposit, either by
the deposit id in the transfer comment or by the amount.

Run:  python -m tests.test_auto_payments
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_auto.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")
os.environ["WALLET"] = "UQAUhd7_xqX1M8ybng3_6NEUH79tAZpHOa8Y6Agkzn9Z74U2"

from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import auto_payments, deposits as dep  # noqa: E402
from bot.core.services import economy  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def main() -> None:
    await init_db()

    print("\n=== Comment parsing ===")
    check("comment #12 -> 12", auto_payments._comment_deposit_id("#12") == 12)
    check("comment with text -> digits", auto_payments._comment_deposit_id("deposit #77") == 77)
    check("empty comment -> None", auto_payments._comment_deposit_id("") is None)
    check("no digits -> None", auto_payments._comment_deposit_id("hello") is None)

    print("\n=== Amount matching ===")
    check("normalise rounds to 4 decimals", auto_payments._normalise(1.00009) == 1.0001)
    check("normalise keeps whole numbers", auto_payments._normalise(3.0) == 3.0)

    print("\n=== A matching TON transfer is credited ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 555, "payer2", "Payer")
        before = user.balance
        d = await dep.create_deposit(s, user, dep.METHOD_TON, 3.0)
        deposit_id = d.id
        await s.commit()

    # Pretend a transfer of exactly 3 TON arrived
    async def fake_fetch(wallet, since):
        return [{"hash": "abc123def456", "amount": 3.0, "comment": f"#{deposit_id}"}]

    auto_payments._fetch_incoming = fake_fetch  # type: ignore[assignment]
    credited = await auto_payments.check_once()
    check("deposit credited", credited == [deposit_id], str(credited))

    async with SessionLocal() as s:
        d2 = await dep.get_deposit(s, deposit_id)
        u = await economy.get_or_create_user(s, 555, "payer2", "Payer")
        check("status is credited", d2.status == "credited", d2.status)
        check("tx hash saved", (d2.tx_hash or "").startswith("abc123"), d2.tx_hash or "")
        check("balance credited", abs(u.balance - (before + 3.0)) < 1e-6,
              f"{before}->{u.balance}")

    print("\n=== The same transfer is not credited twice ===")
    credited2 = await auto_payments.check_once()
    check("no second credit", credited2 == [], str(credited2))
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 555, "payer2", "Payer")
        check("balance unchanged", abs(u.balance - (before + 3.0)) < 1e-6, str(u.balance))

    print("\n=== Amount matching without a comment ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 556, "payer3", "Payer")
        d3 = await dep.create_deposit(s, user, dep.METHOD_TON, 5.0)
        third_id = d3.id
        await s.commit()

    async def fake_fetch2(wallet, since):
        return [{"hash": "zzz999", "amount": 5.0, "comment": ""}]

    auto_payments._fetch_incoming = fake_fetch2  # type: ignore[assignment]
    credited3 = await auto_payments.check_once()
    check("credited by amount", credited3 == [third_id], str(credited3))

    print("\n=== An unrelated amount is ignored ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 557, "payer4", "Payer")
        d4 = await dep.create_deposit(s, user, dep.METHOD_TON, 7.0)
        fourth_id = d4.id
        await s.commit()

    async def fake_fetch3(wallet, since):
        return [{"hash": "nomatch", "amount": 1.234, "comment": ""}]

    auto_payments._fetch_incoming = fake_fetch3  # type: ignore[assignment]
    credited4 = await auto_payments.check_once()
    check("unrelated transfer ignored", credited4 == [], str(credited4))
    async with SessionLocal() as s:
        d5 = await dep.get_deposit(s, fourth_id)
        check("deposit still pending", d5.status == "pending", d5.status)

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
