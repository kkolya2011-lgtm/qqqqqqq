"""Дартс (darts) — throw at the board, the closer to the bullseye the bigger
the payout.

The dart lands somewhere on a 0-100 grid.  The distance to the centre
decides the ring and the multiplier; the exact spot is sent back so the
client can draw the throw.
"""
from __future__ import annotations

import math
import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "darts"

BOARD_RADIUS = 100.0

# The rings of the board: (name, outer radius as a fraction of the board,
# multiplier).  The bullseye is a tiny target, so it is rarely hit.
RINGS: tuple[tuple[str, float, float], ...] = (
    ("Бублик", 0.03, 25.0),
    ("Двойное яблочко", 0.09, 9.0),
    ("Тройное поле", 0.20, 4.0),
    ("Одиночное поле", 0.42, 2.0),
    ("Промах", 1.00, 0.0),
)

# How likely the dart is to land in each ring — tuned so the expected payout
# is about 0.85 of the stake.
RING_WEIGHTS: tuple[float, ...] = (0.3, 1.2, 5.0, 23.5, 70.0)


def ring_for(distance: float) -> tuple[int, float]:
    """Return (ring index, multiplier) for a distance from the centre."""
    fraction = distance / BOARD_RADIUS
    for i, (_, edge, mult) in enumerate(RINGS):
        if fraction <= edge:
            return i, mult
    return len(RINGS) - 1, 0.0


def throw_dart() -> tuple[float, float, int, float]:
    """Throw the dart: returns (x, y, ring index, multiplier).

    The ring is picked with a fixed weight table and the landing spot is
    placed inside that ring, so the payout curve stays exactly as designed.
    """
    angle = secrets.randbelow(360) * math.pi / 180.0
    pick = secrets.randbelow(10_000) / 10_000.0 * sum(RING_WEIGHTS)
    acc = 0.0
    ring = len(RINGS) - 1
    for i, weight in enumerate(RING_WEIGHTS):
        acc += weight
        if pick < acc:
            ring = i
            break

    # A spot inside the ring: between the inner edge and the outer edge.
    inner = 0.0 if ring == 0 else RINGS[ring - 1][1]
    outer = RINGS[ring][1]
    radius = BOARD_RADIUS * (
        inner + (outer - inner) * (secrets.randbelow(10_000) / 10_000.0)
    )

    x = math.cos(angle) * radius
    y = math.sin(angle) * radius
    return round(x, 2), round(y, 2), ring, RINGS[ring][2]


async def play(session: AsyncSession, user: User, bet: float) -> dict:
    """Throw one dart and settle the round."""
    await economy.debit(session, user, bet, TxType.BET, note="game darts")

    x, y, ring, raw = throw_dart()
    won = raw >= 1.0
    multiplier = house_multiplier(raw) if won else 0.0

    payout, net = await settle(session, user, bet, multiplier, GAME, f"darts ring {ring}")

    state = GameState({"bet": bet, "x": x, "y": y, "ring": ring, "raw": raw})
    await save_round(session, user, GAME, bet, state, status="finished", profit=net)

    return {
        "game": GAME,
        "x": x,
        "y": y,
        "ring": ring,
        "raw_multiplier": raw,
        "won": won,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }
