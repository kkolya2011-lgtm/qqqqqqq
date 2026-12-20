"""Tune the new games so the house edge is right.

Run:  python -m tests.tune_new_games
"""
from __future__ import annotations

import sys
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def plinko_ev(rows: int, edge: float, centre: float, power: float) -> float:
    slots = rows + 1
    c = (slots - 1) / 2.0
    ev = 0.0
    for k in range(slots):
        chance = comb(rows, k) / (2 ** rows)
        d = abs(k - c) / c
        mult = centre + (edge - centre) * (d ** power)
        ev += chance * mult
    return ev


def darts_ev(rings) -> float:
    """EV of the dart game for the given ring table.

    The dart distance is ``r ** 1.35`` of the board radius, where ``r`` is
    uniform — so small distances are much more likely.
    """
    total = 0.0
    n = 200_000
    for i in range(n):
        r = (i / n) ** 1.35
        for edge, mult in rings:
            if r <= edge:
                total += mult
                break
    return total / n


def wheel_ev(weights) -> float:
    """EV of the wheel for a table of (label, multiplier, weight)."""
    total = sum(mult * weight for _, mult, weight in weights)
    return total / sum(weight for _, _, weight in weights)


print("=== Plinko: find edge/power for RTP ~0.85 ===")
for rows in (8, 10, 12):
    best = None
    for power in (2.6, 3.0, 3.5, 4.0, 4.5, 5.0):
        for edge in (20, 25, 30, 35, 40, 50, 60):
            ev = plinko_ev(rows, edge, 0.2, power)
            if abs(ev - 0.85) < 0.02:
                if best is None or abs(ev - 0.85) < abs(best[0] - 0.85):
                    best = (ev, power, edge)
    print(f"  rows={rows}: {best}")

print("\n=== Darts: ring table ===")
for rings in [
    ((0.005, 25.0), (0.04, 9.0), (0.14, 4.0), (0.35, 2.0), (1.00, 0.0)),
    ((0.003, 25.0), (0.02, 9.0), (0.08, 4.0), (0.25, 2.0), (1.00, 0.0)),
    ((0.002, 25.0), (0.015, 9.0), (0.06, 4.0), (0.20, 2.0), (1.00, 0.0)),
    ((0.001, 25.0), (0.010, 9.0), (0.05, 4.0), (0.18, 2.0), (1.00, 0.0)),
]:
    print(f"  {rings} -> EV {darts_ev(rings):.3f}")

print("\n=== Wheel: sector weights ===")
for table in [
    (("Пусто", 0.0, 34.0), ("x1.2", 1.2, 22.0), ("x1.5", 1.5, 16.0), ("x2", 2.0, 11.0),
     ("x3", 3.0, 8.0), ("x5", 5.0, 5.0), ("x10", 10.0, 2.5), ("x25", 25.0, 1.5)),
    (("Пусто", 0.0, 45.0), ("x1.2", 1.2, 20.0), ("x1.5", 1.5, 14.0), ("x2", 2.0, 9.0),
     ("x3", 3.0, 6.0), ("x5", 5.0, 3.5), ("x10", 10.0, 1.8), ("x25", 25.0, 0.7)),
    (("Пусто", 0.0, 50.0), ("x1.2", 1.2, 18.0), ("x1.5", 1.5, 13.0), ("x2", 2.0, 8.5),
     ("x3", 3.0, 5.5), ("x5", 5.0, 3.0), ("x10", 10.0, 1.5), ("x25", 25.0, 0.5)),
]:
    print(f"  EV {wheel_ev(table):.3f}  {table}")
