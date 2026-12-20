"""End-to-end checks for the new games through the HTTP API.

Run:  python -m tests.test_new_games_api
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_newapi.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")

import httpx  # noqa: E402
from bot.core.db.session import init_db  # noqa: E402

FAILED: list[str] = []


def _safe(text: object) -> str:
    """The console here is cp1251, so drop anything it cannot print."""
    return str(text).encode("ascii", "replace").decode("ascii")


def check(name: str, ok: bool, detail: str = "") -> None:
    detail = _safe(detail)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def main() -> None:
    await init_db()

    transport = httpx.ASGITransport(app=None)
    from bot.app import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", timeout=30
    ) as client:
        # The preview page injects a ready-made init-data for the admin.
        from tests.make_init_data import build_init_data

        user = {
            "id": 8452970548,
            "first_name": "Test",
            "last_name": "Admin",
            "username": "nosaler_admin",
            "language_code": "ru",
        }
        init = build_init_data(os.environ.get("BOT_TOKEN", "123:fake"), user)
        headers = {"X-Init-Data": init}

        print("\n=== The game list contains the new games ===")
        r = await client.get("/api/games", headers=headers)
        ids = [g["id"] for g in r.json()["games"]]
        check("ten games are registered", len(ids) == 10, str(ids))
        for gid in ("plinko", "darts", "wheel", "rps"):
            check(f"{gid} is in the list", gid in ids)

        print("\n=== Plinko ===")
        r = await client.post(
            "/api/games/start",
            headers=headers,
            json={"game": "plinko", "bet": 0.1, "rows": 10},
        )
        check("plinko returns 200", r.status_code == 200, r.text[:120])
        data = r.json()
        check("plinko returns a slot", 0 <= data["slot"] <= 10, str(data.get("slot")))
        check("plinko returns the path", len(data["path"]) == 10, str(len(data.get("path", []))))
        check("plinko returns a multiplier", "multiplier" in data)

        print("\n=== Darts ===")
        r = await client.post(
            "/api/games/start", headers=headers, json={"game": "darts", "bet": 0.1}
        )
        check("darts returns 200", r.status_code == 200, r.text[:120])
        data = r.json()
        check("darts returns coordinates", "x" in data and "y" in data)
        check("darts returns a ring", 0 <= data["ring"] <= 4, str(data.get("ring")))

        print("\n=== Wheel ===")
        r = await client.post(
            "/api/games/start", headers=headers, json={"game": "wheel", "bet": 0.1}
        )
        check("wheel returns 200", r.status_code == 200, r.text[:120])
        data = r.json()
        check("wheel returns a sector", 0 <= data["sector"] <= 7, str(data.get("sector")))
        check("wheel returns a label", bool(data.get("label")), str(data.get("label")))

        print("\n=== Rock-paper-scissors ===")
        for choice in ("rock", "paper", "scissors"):
            r = await client.post(
                "/api/games/start",
                headers=headers,
                json={"game": "rps", "bet": 0.1, "kind": choice},
            )
            check(f"rps accepts {choice}", r.status_code == 200, r.text[:120])
            data = r.json()
            check(f"rps echoes the choice for {choice}",
                data.get("choice") == choice,
                str(data.get("choice")),
            )
            check(
                f"rps outcome for {choice} is valid",
                data.get("outcome") in ("win", "lose", "draw"),
                str(data.get("outcome")),
            )

        print("\n=== The balance stays sane ===")
        r = await client.get("/api/me", headers=headers)
        check("me returns 200", r.status_code == 200)
        bal = r.json().get("balance")
        check("balance is a number", isinstance(bal, (int, float)), str(bal))
        check("balance is not negative", bal >= 0, str(bal))

        print("\n=== Unknown games are rejected ===")
        r = await client.post(
            "/api/games/start", headers=headers, json={"game": "nope", "bet": 1}
        )
        check("unknown game -> 404", r.status_code == 404, str(r.status_code))

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
