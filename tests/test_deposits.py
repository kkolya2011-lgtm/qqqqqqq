"""Tests for the deposit (top-up) flow.

Covers the quote maths for every payment method, the deposit lifecycle and
the admin approval that credits the balance.

Run:  python -m tests.test_deposits
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_deposits.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")
os.environ["STAR_RATE"] = "0.02"
os.environ["SBP_RUB_PER_TON"] = "120"
os.environ["MIN_DEPOSIT"] = "1"
os.environ["MIN_DEPOSIT_STARS"] = "50"
os.environ["MIN_DEPOSIT_RUB"] = "50"
os.environ["MIN_DEPOSIT_TON"] = "0.5"
os.environ["MAX_DEPOSIT"] = "1000"

from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import deposits as dep  # noqa: E402
from bot.core.services import economy  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def main() -> None:
    await init_db()

    print("\n=== Quotes ===")
    q = dep.quote(dep.METHOD_STARS, 1.0)
    check("1 TON costs 50 stars", q.paid_amount == 50, str(q.paid_amount))
    check("stars currency is STAR", q.currency == "STAR", q.currency)
    check("stars credit 1 TON", q.amount_ton == 1.0, str(q.amount_ton))

    q = dep.quote(dep.METHOD_SBP, 1.0)
    check("1 TON costs 120 RUB", q.paid_amount == 120, str(q.paid_amount))
    check("sbp currency is RUB", q.currency == "RUB", q.currency)

    q = dep.quote(dep.METHOD_TON, 2.5)
    check("TON is 1:1", q.paid_amount == 2.5, str(q.paid_amount))

    print("\n=== Limits ===")
    # The minimum is set in the currency that is paid: 50 stars, 50 roubles
    # and 0.5 TON.
    for bad in (0.5, 2000.0):
        try:
            dep.quote(dep.METHOD_STARS, bad)
            check(f"{bad} TON rejected for stars", False)
        except dep.DepositError:
            check(f"{bad} TON rejected for stars", True)
    try:
        dep.quote(dep.METHOD_TON, 0.4)
        check("0.4 TON rejected", False)
    except dep.DepositError:
        check("0.4 TON rejected", True)
    try:
        dep.quote(dep.METHOD_SBP, 0.3)
        check("0.3 TON rejected for sbp", False)
    except dep.DepositError:
        check("0.3 TON rejected for sbp", True)
    try:
        dep.quote("crypto", 1.0)
        check("unknown method rejected", False)
    except dep.DepositError:
        check("unknown method rejected", True)

    print("\n=== The smallest top-ups are accepted ===")
    check("0.5 TON goes through", dep.quote(dep.METHOD_TON, 0.5).paid_amount == 0.5)
    check("50 stars go through", dep.quote(dep.METHOD_STARS, 1.0).paid_amount == 50)
    check("50 roubles go through",
          dep.quote(dep.METHOD_SBP, 50 / 120).paid_amount == 50)

    print("\n=== Gram is gone ===")
    check("no gram method", not hasattr(dep, "METHOD_GRAM"))
    check("gram not in METHODS", "gram" not in dep.METHODS)
    check("exactly 3 methods", len(dep.METHODS) == 3, str(dep.METHODS))
    try:
        dep.quote("gram", 1.0)
        check("gram quote rejected", False)
    except dep.DepositError:
        check("gram quote rejected", True)

    print("\n=== Payment instructions ===")
    ins = dep.payment_instructions(dep.METHOD_SBP, dep.quote(dep.METHOD_SBP, 2.0))
    check("sbp returns a QR payload", "qr_payload" in ins and ins["qr_payload"])
    check("sbp QR has the amount", "240" in ins["qr_payload"], ins.get("qr_payload", ""))
    check("sbp QR has the phone", "phone=" in ins["qr_payload"], ins.get("qr_payload", ""))

    ins = dep.payment_instructions(dep.METHOD_STARS, dep.quote(dep.METHOD_STARS, 1.0))
    check("stars invoice kind", ins["kind"] == "stars_invoice", ins["kind"])
    check("stars currency XTR", ins["currency"] == "XTR", ins["currency"])

    ins = dep.payment_instructions(dep.METHOD_TON, dep.quote(dep.METHOD_TON, 1.0))
    check("ton shows the wallet", "wallet" in ins and ins["wallet"])

    print("\n=== Lifecycle ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 777, "payer", "Payer")
        before = user.balance

        d = await dep.create_deposit(s, user, dep.METHOD_STARS, 5.0)
        check("deposit created", d.id is not None)
        check("deposit is pending", d.status == "pending", d.status)
        check("deposit amount stored", d.amount == 5.0, str(d.amount))
        check("stars count stored", d.paid_amount == 250, str(d.paid_amount))

        rows = await dep.list_deposits(s, user)
        check("deposit listed", len(rows) == 1, str(len(rows)))

        await dep.credit_deposit(s, d, "test")
        await s.commit()
        check("balance credited", abs(user.balance - (before + 5.0)) < 1e-6,
              f"{before}->{user.balance}")

        # crediting twice must not pay out twice
        await dep.credit_deposit(s, d, "test again")
        await s.commit()
        check("no double credit", abs(user.balance - (before + 5.0)) < 1e-6,
              f"{user.balance}")

        d2 = await dep.create_deposit(s, user, dep.METHOD_SBP, 3.0)
        await dep.reject_deposit(s, d2, "no money")
        await s.commit()
        check("deposit rejected", d2.status == "rejected", d2.status)
        check("rejected does not credit", abs(user.balance - (before + 5.0)) < 1e-6,
              f"{user.balance}")

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
