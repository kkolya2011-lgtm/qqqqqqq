"""Апгрейдер (upgrader) — cash out at a chosen multiplier, or lose it all.

The player picks a target multiplier; the server decides the outcome with a
probability that keeps the house edge. Choosing a bigger target means a bigger
payout but a lower win chance.
"""
from __future__ import annotations

import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "upgrader"

MIN_TARGET = 1.2
MAX_TARGET = 50.0


def win_chance(target: float) -> float:
    """Probability of surviving to `target` (fair curve before the house edge)."""
    target = max(MIN_TARGET, min(MAX_TARGET, float(target)))
    # A fair crash game has chance = 1/target; we shave a bit off via the edge.
    return round((1.0 / target) * (1.0 - 0.04), 6)


async def start(
    session: AsyncSession, user: User, bet: float, target: float
) -> dict:
    target = max(MIN_TARGET, min(MAX_TARGET, float(target)))
    await economy.debit(session, user, bet, TxType.BET, note=f"game upgrader x{target}")

    # The roll happens server-side before the client sees anything.
    roll = secrets.randbelow(1_000_000) / 1_000_000.0
    won = roll < win_chance(target)

    state = GameState({"bet": bet, "target": target, "won": won, "roll": roll})

    if won:
        multiplier = house_multiplier(target)
        payout, net = await settle(session, user, bet, multiplier, GAME, f"upgrader win x{target}")
        status = "finished"
    else:
        multiplier = 0.0
        net = -bet
        user.total_wagered = (user.total_wagered or 0) + bet
        user.games_played = (user.games_played or 0) + 1
        await session.flush()
        status = "finished"

    state.data.update({"phase": "done", "multiplier": multiplier})
    await save_round(session, user, GAME, bet, state, status=status, profit=net)

    return {
        "game": GAME,
        "target": target,
        "won": won,
        "multiplier": multiplier,
        "payout": payout if won else 0,
        "profit": net,
        "chance": win_chance(target),
        "balance": user.balance,
    }


async def preview(session: AsyncSession, user: User, target: float) -> dict:
    """Return the odds for a target multiplier without playing."""
    target = max(MIN_TARGET, min(MAX_TARGET, float(target)))
    return {
        "target": target,
        "chance": win_chance(target),
        "payout_per_100": int(round(100 * house_multiplier(target))),
    }
