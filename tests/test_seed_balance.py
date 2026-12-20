"""Checks the seeded chance tables.

Every case table must sum to exactly 100 %, and the average payout must be
below the case price so the house keeps an edge.

Run:  python -m tests.test_seed_balance
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.core.services.seed_data import DEFAULT_CASES, DEFAULT_DROPS  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" [{detail}]" if detail else ""))
    if not ok:
        FAILED.append(name)


def main() -> None:
    print("=== Case chance tables ===")
    for c in DEFAULT_CASES:
        total = sum(i["chance"] for i in c["items"])
        avg = sum(i["chance"] * i["value"] for i in c["items"]) / 100.0
        price = float(c["price"])
        check(f"{c['slug']:<12} sums to 100", abs(total - 100.0) < 1e-6, f"{total}")
        if price > 0:
            rtp = avg / price
            check(f"{c['slug']:<12} house edge kept", rtp < 1.0, f"RTP {rtp:.3f}")
        else:
            check(f"{c['slug']:<12} free case pays something", avg > 0, f"avg {avg:.3f}")

    print("\n=== Every case has a real jackpot slice ===")
    for c in DEFAULT_CASES:
        top = max(c["items"], key=lambda i: i["value"])
        check(
            f"{c['slug']:<12} top drop is drawable",
            top["chance"] > 0,
            f"{top['name']} {top['chance']}%",
        )

    print("\n=== Global drop pool ===")
    total = sum(d["chance"] for d in DEFAULT_DROPS)
    check("pool sums to 100", abs(total - 100.0) < 1e-6, f"{total}")
    legend = [d for d in DEFAULT_DROPS if d["tier"] == "legend"]
    check("legend drop is drawable", legend and legend[0]["chance"] > 0,
          f"{legend[0]['chance']}%" if legend else "none")

    print(f"\n  PASSED: {len(FAILED) == 0}   FAILED: {len(FAILED)}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
