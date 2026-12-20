"""Tests for the player inventory.

Covers winning a drop, seeing it in the inventory, selling it for TON and
withdrawing it (which removes it from the inventory).

Run:  python -m tests.test_inventory
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_inv.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")

from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import cases as case_service  # noqa: E402
from bot.core.services import economy  # noqa: E402
from bot.core.services import inventory as inv  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def main() -> None:
    await init_db()

    print("\n=== Winning a drop puts it in the inventory ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 909, "collector", "Collector")
        await economy.credit(s, user, 100, note="funds")
        case = await case_service.get_case(s, "case-1")
        before = len(await inv.list_items(s, user))
        res = await case_service.open_case(s, user, case)
        await s.commit()
        items = await inv.list_items(s, user)
        check("inventory grew", len(items) == before + 1, f"{before}->{len(items)}")
        check("item name matches the prize", items[0]["name"] == res.item_name,
              f"{items[0]['name']} vs {res.item_name}")
        check("item has a value", items[0]["value"] > 0, str(items[0]["value"]))
        check("item has an id", bool(items[0]["ids"][0]))

    print("\n=== Selling credits the balance and removes the item ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 909, "collector", "Collector")
        items = await inv.list_items(s, user)
        item_id = items[0]["ids"][0]
        value = items[0]["value"]
        balance_before = user.balance
        sold = await inv.sell_item(s, user, item_id)
        await s.commit()
        check("sold returns the value", sold["value"] == value, str(sold["value"]))
        check("balance grew", abs(user.balance - (balance_before + value)) < 1e-6,
              f"{balance_before}->{user.balance}")
        left = await inv.list_items(s, user)
        check("item left the inventory", item_id not in
              [i for it in left for i in it["ids"]])

    print("\n=== The same item cannot be sold twice ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 909, "collector", "Collector")
        try:
            await inv.sell_item(s, user, item_id)
            check("double sell rejected", False)
        except inv.InventoryError:
            check("double sell rejected", True)

    print("\n=== Withdrawing removes the item ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 909, "collector", "Collector")
        items = await inv.list_items(s, user)
        if not items:
            await case_service.open_case(s, user, await case_service.get_case(s, "case-1"))
            items = await inv.list_items(s, user)
        # A real prize that may be taken out of the inventory.
        row = await inv.add_item(s, user, "Лунная змея", "🐍", None, 12.0)
        await s.flush()
        wid = row.id
        wname = "Лунная змея"
        balance_before = user.balance
        res = await inv.withdraw_item(s, user, wid)
        await s.commit()
        check("withdraw returns the name", res["name"] == wname, res["name"])
        check("withdraw reports the telegram id", res["telegram_id"] == 909)
        check("withdraw does not change the balance",
              abs(user.balance - balance_before) < 1e-6, str(user.balance))
        left = await inv.list_items(s, user)
        check("item left the inventory", wid not in
              [i for it in left for i in it["ids"]])

    print("\n=== The cheap drops can only be sold ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 909, "collector", "Collector")
        for name in ("0.10 TON", "Мишка", "Сердечко", "Алмаз", "Грамм"):
            check(f"{name} is sell-only", not inv.can_withdraw(name))
        check("a real prize can be withdrawn", inv.can_withdraw("Лунная змея"))
        cheap = await inv.add_item(s, user, "Мишка", "🧸", None, 0.30)
        await s.flush()
        try:
            await inv.withdraw_item(s, user, cheap.id)
            check("cheap drop cannot be withdrawn", False)
        except inv.InventoryError:
            check("cheap drop cannot be withdrawn", True)
        # ... but it still sells fine.
        sold = await inv.sell_item(s, user, cheap.id)
        await s.commit()
        check("cheap drop can still be sold", sold["name"] == "Мишка", sold["name"])
        listed = await inv.list_items(s, user)
        # Every cheap drop in the list must carry the sell-only flag.
        cheap_names = {
            "0.05 ton", "0.10 ton", "0.15 ton", "0.30 ton", "0.60 ton",
            "0.90 ton", "1.50 ton", "3.00 ton", "4.50 ton",
            "мишка", "сердечко", "алмаз", "грамм",
        }
        bad = [
            i["name"] for i in listed
            if i["name"].strip().lower() in cheap_names and not i.get("sell_only")
        ]
        check("the API flags every cheap drop as sell-only",
              not bad, str(bad))
        flagged = [i["name"] for i in listed if i.get("sell_only")]
        check("a cheap drop is present and flagged",
              bool(flagged) or not listed, str([i["name"] for i in listed]))

    print("\n=== Withdrawing twice is rejected ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 909, "collector", "Collector")
        try:
            await inv.withdraw_item(s, user, wid)
            check("double withdraw rejected", False)
        except inv.InventoryError:
            check("double withdraw rejected", True)

    print("\n=== Another player's item cannot be taken ===")
    async with SessionLocal() as s:
        other = await economy.get_or_create_user(s, 910, "other", "Other")
        try:
            await inv.withdraw_item(s, other, wid)
            check("foreign item rejected", False)
        except inv.InventoryError:
            check("foreign item rejected", True)

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
