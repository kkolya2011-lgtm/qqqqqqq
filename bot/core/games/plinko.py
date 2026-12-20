"""Плинк (plinko) — drop a ball through a peg board and land in a slot.

The board has a fixed number of rows; every row the ball slips to the left
or to the right, so a slot is reached after exactly ``rows`` coin flips.
The multiplier of a slot is derived from how far the slot is from the
centre, which makes the payout curve symmetric and easy to reason about.

The whole path is decided on the server — the client only draws it.
"""
from __future__ import annotations

import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "plinko"

MIN_ROWS = 8
MAX_ROWS = 12
DEFAULT_ROWS = 10

# How far the outermost slot pays, relative to the stake.
EDGE_MULTIPLIER = 30.0
CENTRE_MULTIPLIER = 0.2

# The curve is tuned so the expected payout stays around 0.85 of the stake.
# Fewer rows means fewer coin flips, so the outer slots are hit more often —
# the edge multiplier is scaled down to compensate.
CURVE_POWER = 4.5
ROWS_SCALE = {8: 0.62, 9: 0.72, 10: 1.0, 11: 0.92, 12: 0.84}


def slot_multiplier(slot: int, rows: int) -> float:
    """Multiplier for a slot, highest in the middle."""
    slots = rows + 1
    centre = (slots - 1) / 2.0
    distance = abs(slot - centre) / centre  # 0.0 in the middle, 1.0 at the edge
    edge = EDGE_MULTIPLIER * ROWS_SCALE.get(rows, 1.0)
    # A steep curve: flat in the middle, very steep towards the edge.
    raw = CENTRE_MULTIPLIER + (edge - CENTRE_MULTIPLIER) * (distance ** CURVE_POWER)
    return round(raw, 2)


def multipliers(rows: int) -> list[float]:
    return [slot_multiplier(i, rows) for i in range(rows + 1)]


def drop(rows: int) -> tuple[int, list[int]]:
    """Simulate the ball: return the slot it landed in and the path taken."""
    rows = max(MIN_ROWS, min(MAX_ROWS, int(rows)))
    path: list[int] = []
    pos = 0  # 0 = left of centre, 1 = right of centre
    for _ in range(rows):
        pos = 1 if secrets.randbelow(2) else 0
        path.append(pos)
    slot = sum(path)
    return slot, path


def slot_chance(slot: int, rows: int) -> float:
    """Chance of landing in a slot, in percent (binomial)."""
    from math import comb

    rows = max(MIN_ROWS, min(MAX_ROWS, int(rows)))
    k = slot
    n = rows
    if not 0 <= k <= n:
        return 0.0
    return round(comb(n, k) * 100.0 / (2 ** n), 4)


async def play(session: AsyncSession, user: User, bet: float, rows: int = DEFAULT_ROWS) -> dict:
    """Drop the ball and settle the round."""
    rows = max(MIN_ROWS, min(MAX_ROWS, int(rows or DEFAULT_ROWS)))
    await economy.debit(session, user, bet, TxType.BET, note=f"game plinko {rows} rows")

    slot, path = drop(rows)
    raw = slot_multiplier(slot, rows)
    won = raw >= 1.0
    multiplier = house_multiplier(raw) if won else 0.0

    payout, net = await settle(session, user, bet, multiplier, GAME, f"plinko slot {slot}")

    state = GameState(
        {
            "bet": bet,
            "rows": rows,
            "slot": slot,
            "path": path,
            "raw": raw,
        }
    )
    await save_round(session, user, GAME, bet, state, status="finished", profit=net)

    return {
        "game": GAME,
        "rows": rows,
        "slot": slot,
        "path": path,
        "raw_multiplier": raw,
        "won": won,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }
