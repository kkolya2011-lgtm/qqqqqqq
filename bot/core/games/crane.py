"""Кран (crane / claw machine) — timing skill game.

The claw sweeps over a field; the player stops it. Closer to the prize = bigger
multiplier. Hitting the exact prize gives the top multiplier.
"""
from __future__ import annotations

import random

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "crane"

MAX_MULTIPLIER = 4.0
MIN_MULTIPLIER = 0.0
# distance (0..1) at which the multiplier peaks
PERFECT_ZONE = 0.06


def multiplier_for(distance: float) -> float:
    """Map a distance to the prize (0 = dead centre) onto a multiplier."""
    distance = max(0.0, min(1.0, distance))
    if distance <= PERFECT_ZONE:
        raw = MAX_MULTIPLIER
    else:
        # smooth falloff from the perfect zone to zero
        t = (distance - PERFECT_ZONE) / (1.0 - PERFECT_ZONE)
        raw = MAX_MULTIPLIER * (1.0 - t) ** 1.6
    return house_multiplier(raw)


async def start(session: AsyncSession, user: User, bet: float) -> dict:
    await economy.debit(session, user, bet, TxType.BET, note="game crane")
    # The prize position is decided on the server and never sent to the client,
    # so the player cannot aim at it.
    prize_x = random.random()
    state = GameState(
        {"bet": bet, "claw_x": 0.0, "prize_x": prize_x, "phase": "running"}
    )
    await save_round(session, user, GAME, bet, state)
    return {
        "game": GAME,
        "bet": bet,
        "phase": "running",
        "max_multiplier": house_multiplier(MAX_MULTIPLIER),
        "speed": 0.9 + random.random() * 0.6,
        "prize_x": None,      # server keeps it secret
    }


async def stop(
    session: AsyncSession, user: User, round_id: int, claw_x: float
) -> dict:
    from bot.core.games.base import load_round

    row = await load_round(session, user, GAME)
    if row is None:
        raise ValueError("no active crane round")

    state = GameState.from_json(row.state)
    bet = float(state.data.get("bet", row.bet))
    prize_x = float(state.data.get("prize_x", 0.0))
    claw_x = max(0.0, min(1.0, float(claw_x)))

    distance = abs(claw_x - prize_x)
    multiplier = multiplier_for(distance)
    payout, net = await settle(session, user, bet, multiplier, GAME, "crane")

    state.data.update(
        {
            "claw_x": claw_x,
            "prize_x": prize_x,
            "distance": distance,
            "phase": "done",
            "won": multiplier >= 1.0,
        }
    )
    await save_round(
        session, user, GAME, bet, state, status="finished", profit=net, round_id=row.id
    )

    return {
        "game": GAME,
        "claw_x": claw_x,
        "prize_x": prize_x,
        "distance": round(distance, 4),
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }
