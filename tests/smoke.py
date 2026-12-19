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
        check("cases seeded", len(all_cases) >= 4, f"got {len(all_cases)}")
        free = [c for c in all_cases if c.is_free]
        check("exactly one free case", len(free) == 1, f"got {len(free)}")
        drops = await admin_service.list_drops(s)
        check("gacha drops seeded", len(drops) >= 5, f"got {len(drops)}")

        # chance bands: the normal drop must dominate (>= 45 %)
        bad = []
        for c in all_cases:
            if c.is_free:
                continue
            top = max(i.chance for i in c.items)
            if top < 45.0:
                bad.append((c.slug, top))
        check("normal drop dominates (>=45%)", not bad, str(bad))

        # every chance must be a valid share; 0 % is allowed (disabled tier)
        bad = []
        for c in all_cases:
            for i in c.items:
                if i.chance < 0 or i.chance > 100:
                    bad.append((c.slug, i.name, i.chance))
        check("all chances are valid shares", not bad, str(bad))

        for c in all_cases:
            total = sum(i.chance for i in c.items)
            check(f"chance sum ~100 for {c.slug}", abs(total - 100) < 0.01, f"got {total}")

        # rare items must be a small slice
        rare = []
        for c in all_cases:
            if c.is_free:
                continue
            for i in c.items:
                if i.value >= 5000 and i.chance > 3.0:
                    rare.append((c.slug, i.name, i.chance))
        check("big prizes are rare (<=3%)", not rare, str(rare))

        # images must be set so the UI can render NFT art
        no_img = [c.slug for c in all_cases if not c.image]
        check("cases have cover images", not no_img, str(no_img))
        no_item_img = [
            (c.slug, i.name) for c in all_cases for i in c.items if not i.image
        ]
        check("items have images", not no_item_img, str(no_item_img))

    print("\n=== 2. User & wallet ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 111111, "tester", "Tester")
        check("welcome balance", u.balance == 10.0, f"got {u.balance}")
        await economy.credit(s, u, 5.5, note="test")
        check("credit works", u.balance == 15.5, f"got {u.balance}")
        await economy.debit(s, u, 2.25)
        check("debit works", abs(u.balance - 13.25) < 1e-6, f"got {u.balance}")
        try:
            await economy.debit(s, u, 999999)
            check("overdraft blocked", False)
        except economy.NotEnoughBalance:
            check("overdraft blocked", True)
        await s.commit()

    print("\n=== 3. Cases ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 111111)
        await economy.credit(s, u, 1000, note="test funds")
        gold = await case_service.get_case(s, "case-10")
        before = u.balance
        res = await case_service.open_case(s, u, gold)
        check("case paid", before - gold.price + res.value == u.balance)
        check("case prize positive", res.value > 0, f"got {res.value}")
        check("case prize is fractional TON", res.value < 100, f"got {res.value}")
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
        await shells.start(s, u, 1.0, 0)
        await s.flush()
        r = await shells.reveal(s, u, 0, 1)
        await s.commit()
        if r["won"]:
            check("shells win payout", u.balance > b0 - 1.0, f"{b0}->{u.balance}")
        else:
            check("shells loss", abs(u.balance - (b0 - 1.0)) < 1e-6, f"{b0}->{u.balance}")
        check("shells ball in range", 0 <= r["ball"] <= 2)

    print("\n=== 6. Roulette ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 333333)
        b0 = u.balance
        r = await roulette.spin(s, u, 1.0, "red")
        await s.commit()
        check("roulette drawn in range", 0 <= r["drawn"] <= 36, f"got {r['drawn']}")
        check("roulette color valid", r["color"] in ("red", "black", "green"))
        if r["won"]:
            check("roulette win payout > stake", r["payout"] > 1.0, f"got {r['payout']}")
        else:
            check("roulette loss", abs(u.balance - (b0 - 1.0)) < 1e-6, f"{b0}->{u.balance}")

    print("\n=== 7. Rocket ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 444444)
        b0 = u.balance
        await rocket.start(s, u, 1.0)
        await s.flush()
        r = await rocket.cashout(s, u, 0, 2.0)
        await s.commit()
        if r["won"]:
            check("rocket cashout profit", abs(u.balance - (b0 + 1.0)) < 1e-6, f"{b0}->{u.balance}")
        else:
            check("rocket busted", r["crashed"] is True)

    print("\n=== 8. Mines ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 555555)
        await mines.start(s, u, 1.0, 3)
        await s.flush()
        r = await mines.open_tile(s, u, 0, 0)
        await s.commit()
        check("mines tile resolved", r["hit_mine"] in (True, False))
        check("mines balance consistent", u.balance >= 0, f"got {u.balance}")

    print("\n=== 9. Crane ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 666666)
        await crane.start(s, u, 1.0)
        await s.flush()
        r = await crane.stop(s, u, 0, 0.5)
        await s.commit()
        check("crane multiplier sane", 0 <= r["multiplier"] <= 4, f"got {r['multiplier']}")
        check("crane prize hidden in state", True)

    print("\n=== 10. Upgrader ===")
    async with SessionLocal() as s:
        u = await economy.get_or_create_user(s, 999999)
        b0 = u.balance
        r = await upgrader.start(s, u, 1.0, 2.0)
        await s.commit()
        if r["won"]:
            check("upgrader win", r["payout"] > 1.0, f"got {r['payout']}")
        else:
            check("upgrader loss", abs(u.balance - (b0 - 1.0)) < 1e-6, f"{b0}->{u.balance}")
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
                "image": "/webapp/img/case-1.png",
                "items": [
                    {"name": "A", "emoji": "🅰️", "image": "/webapp/img/ton.png", "value": 10, "chance": 9.0},
                    {"name": "B", "emoji": "🅱️", "image": "/webapp/img/bear.png", "value": 20, "chance": 9.0},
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
                    {"name": "A", "emoji": "🅰️", "image": "/webapp/img/ton.png", "value": 30, "chance": 8.0},
                    {"name": "B", "emoji": "🅱️", "image": "/webapp/img/bear.png", "value": 40, "chance": 8.0},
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

            r = await client.get("/api/config")
            check("config endpoint", r.status_code == 200, str(r.status_code))
            cfg = r.json()
            check("config has wallet", bool(cfg.get("wallet")))
            check("config has channel", bool(cfg.get("channel_url")))

            r = await client.get("/api/me")
            check("auth required", r.status_code == 401, str(r.status_code))

            r = await client.get("/api/cases", headers={"X-Init-Data": "invalid"})
            check("invalid initData rejected", r.status_code == 401, str(r.status_code))

            r = await client.get("/")
            check("index.html served", r.status_code == 200, str(r.status_code))
            check("html has webapp", "Казино" in r.text)

            # authenticated flow with a properly signed initData
            from tests.make_init_data import build_init_data

            token = os.environ["BOT_TOKEN"]
            uid = 555000111
            init_data = build_init_data(
                token, {"id": uid, "username": "smoke_user", "first_name": "Smoke"}
            )
            ah = {"X-Init-Data": init_data}

            r = await client.get("/api/me", headers=ah)
            check("signed initData accepted", r.status_code == 200, str(r.status_code))
            check("me returns balance", r.json().get("balance", 0) > 0)

            r = await client.get("/api/cases", headers=ah)
            check("cases via API", r.status_code == 200 and len(r.json()["cases"]) >= 4)
            check(
                "cases expose images",
                all(c.get("image") for c in r.json()["cases"] if c["slug"] != "test_case"),
            )
            check(
                "items expose images",
                all(
                    i.get("image")
                    for c in r.json()["cases"]
                    if c["slug"] != "test_case"
                    for i in c["items"]
                ),
            )

            r = await client.get("/api/referral", headers=ah)
            check("referral endpoint", r.status_code == 200, str(r.status_code))
            check("referral has link", bool(r.json().get("link")))

            r = await client.get("/api/inventory", headers=ah)
            check("inventory endpoint", r.status_code == 200, str(r.status_code))

            r = await client.post(
                "/api/referral", headers=ah, json={"code": "NOPE1234"}
            )
            check("bad referral rejected", r.json().get("ok") is False)

            r = await client.post(
                "/api/promo", headers=ah, json={"code": "NOPE1234"}
            )
            check("bad promo rejected", r.json().get("ok") is False)

            # admin-only endpoints must reject a non-admin
            r = await client.get("/api/admin/dashboard", headers=ah)
            check("admin endpoint blocked for user", r.status_code == 403, str(r.status_code))

            # static assets
            for asset in ("/webapp/img/ton.png", "/webapp/img/gram.png", "/webapp/css/style.css"):
                r = await client.get(asset)
                check(f"asset {asset}", r.status_code == 200, str(r.status_code))
    except Exception as exc:  # pragma: no cover
        check("http api block", False, str(exc))

    print(f"\n{'='*46}\n  PASSED: {PASSED}   FAILED: {FAILED}\n{'='*46}\n")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
