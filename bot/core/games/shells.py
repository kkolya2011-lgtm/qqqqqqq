"""Наперстки (three shells) — classic shell game with a 2/3 win chance."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy
from bot.core.db.models import TxType

GAME = "shells"

# 2 of 3 shells hold the ball -> 66.6% raw, cut by the house edge
RAW_WIN_MULTIPLIER = 1.5
LOSS_MULTIPLIER = 0.0


async def start(
    session: AsyncSession, user: User, bet: float, choice: int = 0
) -> dict:
    """Start a shells round. `choice` is the shell index the player picked."""
    choice = int(choice) % 3
    await economy.debit(session, user, bet, TxType.BET, note="game shells")

    state = GameState(
        {
            "choice": choice,
            "bet": bet,
            "ball": 0,          # filled at reveal time
            "revealed": False,
            "phase": "shuffling",
        }
    )
    await save_round(session, user, GAME, bet, state)

    return {
        "game": GAME,
        "bet": bet,
        "choice": choice,
        "phase": "shuffling",
        "multiplier": house_multiplier(RAW_WIN_MULTIPLIER),
    }


async def reveal(
    session: AsyncSession, user: User, round_id: int, rng_roll: int
) -> dict:
    """Reveal the ball. `rng_roll` is a random int in [0, 3)."""
    from bot.core.games.base import load_round

    row = await load_round(session, user, GAME)
    if row is None:
        raise ValueError("no active shells round")

    state = GameState.from_json(row.state)
    ball = int(rng_roll) % 3
    choice = int(state.data.get("choice", 0))
    bet = float(state.data.get("bet", row.bet))

    won = ball == choice
    multiplier = house_multiplier(RAW_WIN_MULTIPLIER) if won else LOSS_MULTIPLIER
    payout, net = await settle(session, user, bet, multiplier, GAME, "shells win" if won else "shells loss")

    state.data.update({"ball": ball, "revealed": True, "phase": "done", "won": won})
    await save_round(
        session,
        user,
        GAME,
        bet,
        state,
        status="finished",
        profit=net,
        round_id=row.id,
    )

    return {
        "game": GAME,
        "ball": ball,
        "choice": choice,
        "won": won,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
        "multiplier": multiplier,
    }
