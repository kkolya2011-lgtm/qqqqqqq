"""Tests for the new games: plinko, darts, wheel and rock-paper-scissors.

The math matters most: every game must keep the house edge and must never
pay out more than the stake allows.

Run:  python -m tests.test_new_games
"""
from __future__ import annotations

import asyncio
import os
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_newgames.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")

from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.games import darts, plinko, rps, wheel  # noqa: E402
from bot.core.services import economy  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


def main() -> None:
    print("=== Plinko ===")
    for rows in (8, 10, 12):
        mults = plinko.multipliers(rows)
        check(f"{rows} rows: {len(mults)} slots", len(mults) == rows + 1)
        check(f"{rows} rows: centre is the smallest", mults[rows // 2] == min(mults))
        check(f"{rows} rows: edges are the biggest", mults[0] == max(mults) and mults[-1] == max(mults))
        check(f"{rows} rows: symmetric", abs(mults[0] - mults[-1]) < 1e-9)
        # the expected payout must stay under the stake
        ev = sum(plinko.slot_chance(i, rows) / 100.0 * mults[i] for i in range(len(mults)))
        check(f"{rows} rows: RTP below 1", ev < 1.0, f"RTP {ev:.3f}")
        chances = [plinko.slot_chance(i, rows) for i in range(rows + 1)]
        check(f"{rows} rows: chances sum to 100", abs(sum(chances) - 100) < 0.01, f"{sum(chances):.4f}")

    slot, path = plinko.drop(10)
    check("drop lands on a valid slot", 0 <= slot <= 10, str(slot))
    check("path has one step per row", len(path) == 10, str(len(path)))
    check("path steps are 0 or 1", all(s in (0, 1) for s in path))

    print("\n=== Darts ===")
    seen = set()
    for _ in range(400):
        x, y, ring, mult = darts.throw_dart()
        check_inside = (x * x + y * y) ** 0.5 <= darts.BOARD_RADIUS + 0.01
        if not check_inside:
            check("dart lands on the board", False, f"{x},{y}")
            break
        seen.add(ring)
    else:
        check("every dart lands on the board", True)
    check("several rings are reachable", len(seen) >= 3, str(sorted(seen)))

    # the bullseye must be rare but possible
    bulls = sum(1 for _ in range(3000) if darts.throw_dart()[2] == 0)
    check("bullseye is rare", 0 < bulls < 300, f"{bulls}/3000")
    # the house edge: average payout must stay below 1
    ev = sum(darts.throw_dart()[3] for _ in range(5000)) / 5000.0
    check("darts RTP below 1", ev < 1.0, f"EV {ev:.3f}")

    print("\n=== Wheel ===")
    check("eight sectors", len(wheel.SECTORS) == 8)
    chances = wheel.sector_chances()
    check("chances sum to 100", abs(sum(chances) - 100) < 0.01, f"{sum(chances):.2f}")
    ev = sum(wheel.spin()[1] for _ in range(5000)) / 5000.0
    check("wheel RTP below 1", ev < 1.0, f"EV {ev:.3f}")
    check("jackpot exists", max(m for _, _, m, _ in wheel.SECTORS) == 25.0)

    print("\n=== Rock-paper-scissors ===")
    check("rock beats scissors", rps.resolve("rock", "scissors") == "win")
    check("paper beats rock", rps.resolve("paper", "rock") == "win")
    check("scissors beat paper", rps.resolve("scissors", "paper") == "win")
    check("same is a draw", rps.resolve("rock", "rock") == "draw")
    check("rock loses to paper", rps.resolve("rock", "paper") == "lose")
    ev = sum(2.0 if rps.resolve("rock", rps.bot_choice()) == "win" else 0.0 for _ in range(5000)) / 5000.0
    check("rps win rate is 1/3", abs(ev - 2 / 3) < 0.05, f"{ev:.3f}")

    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
