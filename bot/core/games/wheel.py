"""Колесо фортуны (wheel) — spin a wheel of sectors with different multipliers.

The wheel has eight sectors.  The larger the multiplier, the smaller the
sector, so the expected payout stays below the stake.
"""
from __future__ import annotations

import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "wheel"

# (label, emoji, multiplier, sector weight)
#
# The weights are tuned so the expected payout is about 0.88 of the stake:
# the big multipliers get tiny slivers of the wheel.
SECTORS: tuple[tuple[str, str, float, float], ...] = (
    ("Пусто", "🟤", 0.0, 55.0),
    ("x1.2", "🟢", 1.2, 17.0),
    ("x1.5", "🔵", 1.5, 12.0),
    ("x2", "🟡", 2.0, 8.0),
    ("x3", "🟠", 3.0, 4.5),
    ("x5", "🔴", 5.0, 2.4),
    ("x10", "🟣", 10.0, 0.9),
    ("x25", "💎", 25.0, 0.2),
)

TOTAL_WEIGHT = sum(s[3] for s in SECTORS)


def spin() -> tuple[int, float]:
    """Spin the wheel: return the sector index and its raw multiplier."""
    roll = secrets.randbelow(10_000) / 10_000.0 * TOTAL_WEIGHT
    acc = 0.0
    for i, (_, _, mult, weight) in enumerate(SECTORS):
        acc += weight
        if roll < acc:
            return i, mult
    return len(SECTORS) - 1, SECTORS[-1][2]


def sector_chances() -> list[float]:
    return [round(w / TOTAL_WEIGHT * 100.0, 2) for _, _, _, w in SECTORS]


async def play(session: AsyncSession, user: User, bet: float) -> dict:
    """Spin the wheel and settle the round."""
    await economy.debit(session, user, bet, TxType.BET, note="game wheel")

    index, raw = spin()
    label, emoji, _, _ = SECTORS[index]
    won = raw >= 1.0
    multiplier = house_multiplier(raw) if won else 0.0

    payout, net = await settle(session, user, bet, multiplier, GAME, f"wheel {label}")

    state = GameState({"bet": bet, "sector": index, "label": label, "raw": raw})
    await save_round(session, user, GAME, bet, state, status="finished", profit=net)

    return {
        "game": GAME,
        "sector": index,
        "label": label,
        "emoji": emoji,
        "raw_multiplier": raw,
        "won": won,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }
