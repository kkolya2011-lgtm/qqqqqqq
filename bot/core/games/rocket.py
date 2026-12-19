"""Ракетка (rocket / crash) — cash out before the rocket explodes."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, save_round, settle
from bot.core.services import economy

GAME = "rocket"

# crash point distribution: mostly early crashes, rare big multipliers
MAX_MULTIPLIER = 1000.0


def crash_multiplier() -> float:
    """Generate a crash point using the classic inverse-CDF distribution."""
    import math
    import secrets

    # 1/297 chance of a 1000x instant bust, otherwise a 1/(1-e) shaped curve
    edge = 0.04
    if secrets.randbelow(297) == 0:
        return MAX_MULTIPLIER
    r = secrets.randbelow(10_000) / 10_000.0
    raw = 1.0 / (1.0 - r * (1.0 - edge))
    return round(min(raw, MAX_MULTIPLIER), 2)


async def start(session: AsyncSession, user: User, bet: float) -> dict:
    await economy.debit(session, user, bet, TxType.BET, note="game rocket")
    state = GameState({"bet": bet, "crash": crash_multiplier(), "cashed_at": None, "phase": "flying"})
    await save_round(session, user, GAME, bet, state)
    # The crash point is NOT sent to the client before cash-out.
    return {"game": GAME, "bet": bet, "phase": "flying"}


async def cashout(
    session: AsyncSession, user: User, round_id: int, current_multiplier: float
) -> dict:
    """Cash out at the given multiplier. Fails if the rocket already crashed."""
    from bot.core.games.base import load_round

    row = await load_round(session, user, GAME)
    if row is None:
        raise ValueError("no active rocket round")

    state = GameState.from_json(row.state)
    bet = float(state.data.get("bet", row.bet))
    crash = float(state.data.get("crash", 2.0))

    current = round(float(current_multiplier), 2)
    if current >= crash:
        state.data.update({"phase": "crashed", "cashed_at": None})
        await save_round(session, user, GAME, bet, state, status="finished", profit=-bet, round_id=row.id)
        return {
            "game": GAME,
            "won": False,
            "crashed": True,
            "crash_multiplier": crash,
            "payout": 0,
            "profit": -bet,
            "balance": user.balance,
        }

    payout, net = await settle(session, user, bet, current, GAME, "rocket cashout")
    state.data.update({"phase": "cashed", "cashed_at": current})
    await save_round(session, user, GAME, bet, state, status="finished", profit=net, round_id=row.id)

    return {
        "game": GAME,
        "won": True,
        "cashed_at": current,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }


async def crash(session: AsyncSession, user: User, round_id: int) -> dict:
    """The rocket crashed — the round is lost."""
    from bot.core.games.base import load_round

    row = await load_round(session, user, GAME)
    if row is None:
        raise ValueError("no active rocket round")
    state = GameState.from_json(row.state)
    bet = float(state.data.get("bet", row.bet))
    crash = float(state.data.get("crash", 2.0))

    state.data.update({"phase": "crashed"})
    await save_round(session, user, GAME, bet, state, status="finished", profit=-bet, round_id=row.id)
    user.total_wagered = (user.total_wagered or 0) + bet
    user.games_played = (user.games_played or 0) + 1
    await session.flush()

    return {
        "game": GAME,
        "won": False,
        "crashed": True,
        "crash_multiplier": crash,
        "payout": 0,
        "profit": -bet,
        "balance": user.balance,
    }
