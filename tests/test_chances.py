"""Statistically verify the case chance tables.

Opens every case a large number of times and checks that the observed
distribution is close to the published chances.

Run:  python -m tests.test_chances
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

DB = Path(tempfile.gettempdir()) / "casino_chances.db"
if DB.exists():
    DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB.as_posix()}"
os.environ.setdefault("BOT_TOKEN", "123:fake")
os.environ.setdefault("ADMIN_IDS", "1")

from bot.core.db.models import Case  # noqa: E402
from bot.core.db.session import SessionLocal, init_db  # noqa: E402
from bot.core.services import cases as case_service  # noqa: E402
from bot.core.services import economy  # noqa: E402

ROUNDS = 4000
TOLERANCE = 3.0  # percentage points

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


async def main() -> None:
    await init_db()
    async with SessionLocal() as s:
        all_cases = list(await s.scalars(__import__("sqlalchemy").select(Case)))
        user = await economy.get_or_create_user(s, 4242, "chance_tester", "Tester")
        await economy.credit(s, user, 100_000, note="test funds")

        for case in all_cases:
            expected = {i.name: float(i.chance) for i in case.items if i.chance > 0}
            if not expected:
                continue
            seen: Counter[str] = Counter()
            for _ in range(ROUNDS):
                res = await case_service.open_case(s, user, case, force_free=True)
                seen[res.item_name] += 1

            print(f"\n  {case.name} (price {case.price} TON)")
            worst = 0.0
            for name, pct in expected.items():
                got = 100.0 * seen.get(name, 0) / ROUNDS
                diff = abs(got - pct)
                worst = max(worst, diff)
                flag = "ok " if diff <= TOLERANCE else "BAD"
                print(f"    {flag} {name:<24} expected {pct:>5.1f}%  got {got:>5.1f}%")
            check(
                f"{case.name}: distribution within {TOLERANCE}pp",
                worst <= TOLERANCE,
                f"worst deviation {worst:.1f}pp",
            )
            # nothing outside the table may appear
            extra = set(seen) - set(expected)
            check(f"{case.name}: no unexpected drops", not extra, str(extra))

        await s.commit()

    try:
        DB.unlink(missing_ok=True)
    except OSError:
        pass
    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    asyncio.run(main())
