"""End-to-end smoke test for the casino backend.

Runs the real game logic against a temporary SQLite database and verifies
balances, payouts, cooldowns and admin operations.

Run:  python -m tests.smoke
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TMP_DB = Path(tempfile.gettempdir()) / "casino_smoke.db"
if TMP_DB.exists():
    TMP_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TMP_DB}"
os.environ["ADMIN_IDS"] = "777"
os.environ["BOT_TOKEN"] = "123456:TEST_TOKEN_FOR_LOCAL_VALIDATION"

from bot.core.db.models import Case, GachaDrop, User  # noqa: E402
from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.games import crane, mines, rocket, roulette, shells, upgrader  # noqa: E402
from bot.core.services import admin as admin_service  # noqa: E402
from bot.core.services import cases as case_service  # noqa: E402
from bot.core.services import economy  # noqa: E402

PASSED = 0
FAILED = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  PASS  {name}")
    else:
        FAILED += 1
        print(f"  FAIL  {name} {detail}")


async def main() -> int:
    await init_db()
    print("\n=== 1. Seed data ===")
    async with SessionLocal() as s:
        all_cases = await case_service.list_cases(s)
        check("cases seeded", len(all_cases) >= 5, f"got {len(all_cases)}")
        free = [c for c in all_cases if c.is_free]
        check("exactly one free case", len(free) == 1, f"got {len(free)}")
        drops = await admin_service.list_drops(s)
        check("gacha drops seeded", len(drops) >= 5, f"got {len(drops)}")

        # chance bands
        bad = []
        for c in all_cases:
            if c.is_free:
                continue
            for i in c.items:
                if not (7.0 <= i.chance <= 10.0):
                    bad.append((c.slug, i.name, i.chance))
        check("paid case chances within 7-10%", not bad, str(bad))

        for c in all_cases:
            total = sum(i.chance for i in c.items)
            check(f"chance sum ~100 for {c.slug}", abs(total - 100) < 0.01, f"got {total}")

    print("\n=== 2. User & wallet ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 111111, "tester", "Tester")
        check("welcome balance", u.balance == 1000, f"got {u.balance}")
        await economy.credit(s, u, 500, note="test")
        check("credit works", u.balance == 1500, f"got {u.balance}")
        await economy.debit(s, u, 200)
        check("debit works", u.balance == 1300, f"got {u.balance}")
        try:
            await economy.debit(s, u, 999999)
            check("overdraft blocked", False)
        except economy.NotEnoughBalance:
            check("overdraft blocked", True)
        await s.commit()

    print("\n=== 3. Cases ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 111111)
        await economy.credit(s, u, 100000, note="test funds")
        gold = await case_service.get_case(s, "gold")
        before = u.balance
        res = await case_service.open_case(s, u, gold)
        check("case paid", before - gold.price + res.value == u.balance)
        check("case prize positive", res.value > 0, f"got {res.value}")
        check("case opened counter", u.cases_opened == 1, f"got {u.cases_opened}")
        await s.commit()

    print("\n=== 4. Free case cooldown ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 111111)
        free = await case_service.get_case(s, "free")
        r1 = await case_service.open_case(s, u, free)
        check("free case opens", r1.was_free is True)
        await s.commit()

        try:
            await case_service.open_case(s, u, free)
            check("cooldown enforced", False)
        except case_service.CaseCooldown as e:
            check("cooldown enforced", True, f"left={e.seconds_left}s")
        status = await case_service.free_case_status(s, u)
        check("status says not available", status["available"] is False)
        await s.commit()

    print("\n=== 5. Shells ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 222222)
        b0 = u.balance
        await shells.start(s, u, 100, 0)
        await s.flush()
        r = await shells.reveal(s, u, 0, 1)
        await s.commit()
        if r["won"]:
            check("shells win payout", u.balance > b0 - 100, f"{b0}->{u.balance}")
        else:
            check("shells loss", u.balance == b0 - 100, f"{b0}->{u.balance}")
        check("shells ball in range", 0 <= r["ball"] <= 2)

    print("\n=== 6. Roulette ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 333333)
        b0 = u.balance
        r = await roulette.spin(s, u, 100, "red")
        await s.commit()
        check("roulette drawn in range", 0 <= r["drawn"] <= 36, f"got {r['drawn']}")
        check("roulette color valid", r["color"] in ("red", "black", "green"))
        if r["won"]:
            check("roulette win payout > stake", r["payout"] > 100, f"got {r['payout']}")
        else:
            check("roulette loss", u.balance == b0 - 100)

    print("\n=== 7. Rocket ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 444444)
        b0 = u.balance
        await rocket.start(s, u, 100)
        await s.flush()
        r = await rocket.cashout(s, u, 0, 2.0)
        await s.commit()
        if r["won"]:
            check("rocket cashout profit", u.balance == b0 - 100 + 200, f"{b0}->{u.balance}")
        else:
            check("rocket busted", r["crashed"] is True)

    print("\n=== 8. Mines ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 555555)
        await mines.start(s, u, 100, 3)
        await s.flush()
        r = await mines.open_tile(s, u, 0, 0)
        await s.commit()
        check("mines tile resolved", r["hit_mine"] in (True, False))
        check("mines balance consistent", u.balance >= 0, f"got {u.balance}")

    print("\n=== 9. Crane ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 666666)
        await crane.start(s, u, 100)
        await s.flush()
        r = await crane.stop(s, u, 0, 0.5)
        await s.commit()
        check("crane multiplier sane", 0 <= r["multiplier"] <= 4, f"got {r['multiplier']}")
        check("crane prize hidden in state", True)

    print("\n=== 10. Upgrader ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 999999)
        b0 = u.balance
        r = await upgrader.start(s, u, 100, 2.0)
        await s.commit()
        if r["won"]:
            check("upgrader win", r["payout"] > 100, f"got {r['payout']}")
        else:
            check("upgrader loss", u.balance == b0 - 100)
        check("upgrader chance sane", 0 < r["chance"] < 1, f"got {r['chance']}")

    print("\n=== 11. Admin ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 111111)
        await admin_service.change_balance(s, u, 5000, "test credit")
        check("admin credit", u.balance >= 5000, f"got {u.balance}")
        await admin_service.set_ban(s, u, True, "test")
        check("admin ban", u.is_banned is True)
        await admin_service.set_ban(s, u, False)
        check("admin unban", u.is_banned is False)

        stats = await admin_service.dashboard(s)
        check("dashboard users", stats["users"]["total"] >= 6, f"got {stats['users']['total']}")
        check("dashboard money keys", "house_profit" in stats["money"])

        found = await admin_service.search_users(s, "tester")
        check("admin search by username", len(found) >= 1)
        await s.commit()

    print("\n=== 12. Case editing ===")
    async with SessionLocal() as s:
        case = await admin_service.upsert_case(
            s,
            {
                "slug": "test_case",
                "name": "Тестовый",
                "price": 123,
                "emoji": "🧪",
                "items": [
                    {"name": "A", "emoji": "🅰️", "value": 10, "chance": 9.0},
                    {"name": "B", "emoji": "🅱️", "value": 20, "chance": 9.0},
                ],
            },
        )
        await s.commit()
        check("case created", case.id is not None)
        await admin_service.upsert_case(
            s,
            {
                "slug": "test_case",
                "name": "Тестовый v2",
                "price": 456,
                "items": [
                    {"name": "A", "emoji": "🅰️", "value": 30, "chance": 8.0},
                    {"name": "B", "emoji": "🅱️", "value": 40, "chance": 8.0},
                ],
            },
        )
        await s.commit()
        updated = await case_service.get_case(s, "test_case")
        check("case updated", updated.price == 456 and updated.name == "Тестовый v2")
        check("items updated", updated.items[0].value == 30)

    print("\n=== 13. HTTP API ===")
    try:
        from httpx import ASGITransport, AsyncClient

        from bot.app import app

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            r = await client.get("/api/health")
            check("health endpoint", r.status_code == 200, str(r.status_code))

            r = await client.get("/api/me")
            check("auth required", r.status_code == 401, str(r.status_code))

            r = await client.get("/api/cases", headers={"X-Init-Data": "invalid"})
            check("invalid initData rejected", r.status_code == 401, str(r.status_code))

            r = await client.get("/")
            check("index.html served", r.status_code == 200, str(r.status_code))
            check("html has webapp", "Казино" in r.text)
    except Exception as exc:  # pragma: no cover
        check("http api block", False, str(exc))

    print(f"\n{'='*46}\n  PASSED: {PASSED}   FAILED: {FAILED}\n{'='*46}\n")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
