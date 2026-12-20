"""Tests for promo codes.

Covers the admin side (creating, listing and deactivating codes) and the
player side (redeeming a code, the usage limit, expiry and the one
redemption per player rule), plus the HTTP API behind the admin panel.

Run:  python -m tests.test_promo
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_promo.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ["ADMIN_IDS"] = "777"

from bot.core.db.models import Base, PromoCode  # noqa: E402
from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import economy  # noqa: E402
from bot.core.services import promo as promo_service  # noqa: E402
from bot.core.services import referral as referral_service  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def _check_legacy_migration() -> None:
    """A database created before the promo rework must still work.

    ``create_all`` never adds a column to an existing table, so the startup
    migration has to add ``promo_codes.expires_at`` on its own.  A separate
    engine is used so the test database of the other checks stays untouched.
    """
    import sqlite3

    from sqlalchemy import select, text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from bot.core.db.models import Base, PromoCode
    from bot.core.db.session import MIGRATIONS

    legacy = Path(tempfile.gettempdir()) / "casino_promo_legacy.db"
    if legacy.exists():
        legacy.unlink()

    con = sqlite3.connect(legacy)
    con.execute(
        """CREATE TABLE promo_codes (
            id INTEGER PRIMARY KEY, code VARCHAR(64) NOT NULL UNIQUE,
            amount FLOAT DEFAULT 0.0, max_uses INTEGER DEFAULT 0,
            uses INTEGER DEFAULT 0, is_active BOOLEAN DEFAULT 1,
            created_at DATETIME)"""
    )
    con.execute(
        "INSERT INTO promo_codes (code, amount, max_uses, uses, is_active)"
        " VALUES ('OLD10', 10.0, 5, 0, 1)"
    )
    con.commit()
    con.close()

    legacy_engine = create_async_engine(f"sqlite+aiosqlite:///{legacy.as_posix()}")
    legacy_session = async_sessionmaker(
        bind=legacy_engine, class_=AsyncSession, expire_on_commit=False
    )
    try:
        async with legacy_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        # the same statement the startup migration runs
        for table, column, definition in MIGRATIONS:
            async with legacy_engine.begin() as conn:
                await conn.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                )

        async with legacy_session() as s:
            rows = (await s.execute(text("PRAGMA table_info(promo_codes)"))).all()
            cols = [r[1] for r in rows]
            check("expires_at column was added", "expires_at" in cols, str(cols))
            row = await s.scalar(select(PromoCode).where(PromoCode.code == "OLD10"))
            check("legacy row is still readable", row is not None and row.amount == 10.0)
            check("legacy row has no expiry", row is not None and row.expires_at is None)

            # the migrated code still works for a player
            user = await economy.get_or_create_user(s, 424242, "legacy", "Legacy")
            before = user.balance
            res = await promo_service.redeem(s, user, "OLD10")
            check("migrated code still redeems", res.get("ok") is True, str(res))
            check(
                "migrated code credited the balance",
                abs(user.balance - (before + 10.0)) < 1e-6,
                f"{before}->{user.balance}",
            )
            await s.commit()
    finally:
        await legacy_engine.dispose()
        try:
            legacy.unlink(missing_ok=True)
        except OSError:
            pass


async def main() -> None:
    await init_db()

    print("\n=== Creating a promo code ===")
    async with SessionLocal() as s:
        promo = await promo_service.create_promo(s, "welcome", 10.0, 100, 30)
        check("code is stored upper-case", promo.code == "WELCOME", promo.code)
        check("amount stored", promo.amount == 10.0, str(promo.amount))
        check("usage counter starts at zero", promo.uses == 0)
        check("code is active", promo.is_active is True)
        check("code expires in 30 days", promo.expires_at is not None)
        days_ahead = (promo.expires_at - promo.created_at).days
        check("expiry is ~30 days away", 29 <= days_ahead <= 31, str(days_ahead))
        check("state is active", promo_service.promo_state(promo) == "active")
        await s.commit()

    print("\n=== Invalid promo codes are rejected ===")
    async with SessionLocal() as s:
        for bad_args, label in (
            (("", 5.0, 0, 0), "empty code"),
            (("   ", 5.0, 0, 0), "blank code"),
            (("X", 0.0, 0, 0), "zero amount"),
            (("X", -5.0, 0, 0), "negative amount"),
            (("X", 5.0, -1, 0), "negative limit"),
            (("X", 5.0, 0, -1), "negative validity"),
        ):
            try:
                await promo_service.create_promo(s, *bad_args)
                check(f"{label} rejected", False)
            except promo_service.PromoError:
                check(f"{label} rejected", True)

        try:
            await promo_service.create_promo(s, "welcome", 5.0)
            check("duplicate code rejected", False)
        except promo_service.PromoError as exc:
            check("duplicate code rejected", "уже существует" in str(exc), str(exc))
        await s.rollback()

    print("\n=== Redemption credits the balance ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 111, "player", "Player")
        before = user.balance

        res = await promo_service.redeem(s, user, "welcome")
        check("redemption succeeds", res.get("ok") is True, str(res))
        check(
            "balance grew by the promo amount",
            abs(user.balance - (before + 10.0)) < 1e-6,
            f"{before}->{user.balance}",
        )
        check("result reports the amount", res.get("amount") == 10.0, str(res.get("amount")))
        check("result reports the balance", abs(res.get("balance", 0) - user.balance) < 1e-6)
        await s.commit()

    print("\n=== The code works only once per player ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 111)
        before = user.balance
        res = await promo_service.redeem(s, user, "WELCOME")
        check("second redemption refused", res.get("ok") is False, str(res))
        check(
            "error mentions the player already used it",
            "уже использовали" in res.get("error", ""),
            res.get("error", ""),
        )
        check("balance unchanged", abs(user.balance - before) < 1e-6, str(user.balance))
        await s.rollback()

    print("\n=== Another player can redeem the same code ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 222, "other", "Other")
        before = user.balance
        res = await promo_service.redeem(s, user, "welcome")
        check("redemption succeeds", res.get("ok") is True, str(res))
        check(
            "balance grew by the promo amount",
            abs(user.balance - (before + 10.0)) < 1e-6,
            f"{before}->{user.balance}",
        )
        await s.commit()

    print("\n=== Unknown / inactive codes ===")
    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 333)
        res = await promo_service.redeem(s, user, "NOPE")
        check("unknown code refused", res.get("ok") is False, str(res))
        check("error mentions not found", "не найден" in res.get("error", ""), res.get("error", ""))

        res = await promo_service.redeem(s, user, "")
        check("empty code refused", res.get("ok") is False, str(res))
        await s.rollback()

    print("\n=== Deactivating a code ===")
    async with SessionLocal() as s:
        turned_off = await promo_service.deactivate_promo(s, "WELCOME")
        check("code found", turned_off is not None)
        check("code is inactive", turned_off.is_active is False)
        check("state is off", promo_service.promo_state(turned_off) == "off")
        await s.commit()

    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 444)
        before = user.balance
        res = await promo_service.redeem(s, user, "WELCOME")
        check("inactive code refused", res.get("ok") is False, str(res))
        check("balance unchanged", abs(user.balance - before) < 1e-6, str(user.balance))
        await s.rollback()

    async with SessionLocal() as s:
        missing = await promo_service.deactivate_promo(s, "NOSUCH")
        check("deactivating an unknown code returns None", missing is None)

    print("\n=== Usage limit ===")
    async with SessionLocal() as s:
        limited = await promo_service.create_promo(s, "twice", 5.0, 2, 0)
        check("no expiry when valid_days is 0", limited.expires_at is None)
        await s.commit()

    for tid in (555, 666):
        async with SessionLocal() as s:
            user = await economy.get_or_create_user(s, tid)
            res = await promo_service.redeem(s, user, "TWICE")
            check(f"player {tid} redeems", res.get("ok") is True, str(res))
            await s.commit()

    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 777)
        res = await promo_service.redeem(s, user, "TWICE")
        check("third redemption refused", res.get("ok") is False, str(res))
        check(
            "error mentions the code is exhausted",
            "исчерпан" in res.get("error", ""),
            res.get("error", ""),
        )
        await s.rollback()

    async with SessionLocal() as s:
        row = await s.scalar(
            __import__("sqlalchemy").select(PromoCode).where(PromoCode.code == "TWICE")
        )
        check("usage counter reached the limit", row.uses == 2, str(row.uses))
        check("state is used_up", promo_service.promo_state(row) == "used_up")

    print("\n=== Expired code ===")
    async with SessionLocal() as s:
        expired = await promo_service.create_promo(s, "old", 7.0, 0, 1)
        expired.expires_at = expired.created_at - timedelta(days=1)
        await s.commit()

    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 888)
        before = user.balance
        res = await promo_service.redeem(s, user, "OLD")
        check("expired code refused", res.get("ok") is False, str(res))
        check(
            "error mentions the expiry",
            "истёк" in res.get("error", ""),
            res.get("error", ""),
        )
        check("balance unchanged", abs(user.balance - before) < 1e-6, str(user.balance))
        await s.rollback()

    print("\n=== Listing ===")
    async with SessionLocal() as s:
        rows = await promo_service.list_promos(s)
        codes = {p.code for p in rows}
        check("all codes are listed", {"WELCOME", "TWICE", "OLD"} <= codes, str(codes))
        active = await promo_service.list_promos(s, only_active=True)
        check(
            "inactive codes are filtered out",
            "WELCOME" not in {p.code for p in active},
            str({p.code for p in active}),
        )

    print("\n=== The old referral helper still works ===")
    async with SessionLocal() as s:
        await promo_service.create_promo(s, "referral", 3.0)
        await s.commit()

    async with SessionLocal() as s:
        user = await economy.get_or_create_user(s, 999, "refuser", "Refuser")
        before = user.balance
        res = await referral_service.redeem_promo(s, user, "referral")
        check("redeem_promo succeeds", res.get("ok") is True, str(res))
        check(
            "balance grew by the promo amount",
            abs(user.balance - (before + 3.0)) < 1e-6,
            f"{before}->{user.balance}",
        )
        await s.commit()

    print("\n=== A legacy database gets the new column ===")
    await _check_legacy_migration()

    print("\n=== Admin HTTP API ===")
    try:
        from httpx import ASGITransport, AsyncClient

        from bot.app import app
        from tests.make_init_data import build_init_data

        token = os.environ["BOT_TOKEN"]
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            admin_headers = {
                "X-Init-Data": build_init_data(
                    token, {"id": 777, "username": "boss", "first_name": "Boss"}
                )
            }
            user_headers = {
                "X-Init-Data": build_init_data(
                    token, {"id": 4242, "username": "plain", "first_name": "Plain"}
                )
            }

            r = await client.get("/api/admin/promos", headers=user_headers)
            check("promo list blocked for a player", r.status_code == 403, str(r.status_code))

            r = await client.get("/api/admin/promos", headers=admin_headers)
            check("promo list allowed for an admin", r.status_code == 200, str(r.status_code))
            check("promo list has rows", len(r.json().get("promos", [])) >= 3)

            r = await client.post(
                "/api/admin/promos",
                headers=admin_headers,
                json={
                    "code": "webcode",
                    "amount": 12.5,
                    "max_uses": 10,
                    "valid_days": 7,
                },
            )
            check("promo created via API", r.status_code == 200, str(r.status_code))
            payload = r.json()
            check("created code is upper-case", payload.get("code") == "WEBCODE", str(payload))
            check("created amount", payload.get("amount") == 12.5, str(payload))
            check("created state", payload.get("state") == "active", str(payload))
            promo_id = payload.get("id")

            r = await client.post(
                "/api/admin/promos",
                headers=admin_headers,
                json={"code": "WEBCODE", "amount": 1.0},
            )
            check("duplicate code rejected via API", r.status_code == 400, str(r.status_code))

            r = await client.post(
                "/api/admin/promos",
                headers=user_headers,
                json={"code": "HACKED", "amount": 1000.0},
            )
            check("promo creation blocked for a player", r.status_code == 403, str(r.status_code))

            r = await client.post(
                f"/api/admin/promos/{promo_id}/toggle", headers=admin_headers
            )
            check("promo toggled off", r.status_code == 200, str(r.status_code))
            check("promo is inactive", r.json().get("is_active") is False, str(r.json()))

            r = await client.post(
                f"/api/admin/promos/{promo_id}/toggle", headers=admin_headers
            )
            check("promo toggled back on", r.json().get("is_active") is True, str(r.json()))

            # a player redeems the code created through the API
            r = await client.post(
                "/api/promo", headers=user_headers, json={"code": "WEBCODE"}
            )
            check("player redeems via API", r.json().get("ok") is True, r.text)
            check("player got the amount", r.json().get("amount") == 12.5, r.text)
    except Exception as exc:  # pragma: no cover
        check("http api block", False, str(exc))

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
