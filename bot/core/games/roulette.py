"""Рулетка (roulette) — 0-36 with colour and range bets."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "roulette"

RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
BLACK = {i for i in range(1, 37) if i not in RED}

# raw payouts (return multiplier including the stake)
PAYOUTS = {
    "number": 36.0,
    "red": 2.0,
    "black": 2.0,
    "even": 2.0,
    "odd": 2.0,
    "low": 2.0,     # 1-18
    "high": 2.0,    # 19-36
    "zero": 36.0,
}


def resolve_bet(kind: str, value: int | None, drawn: int) -> bool:
    if kind == "number":
        return drawn == int(value or 0)
    if kind == "red":
        return drawn in RED
    if kind == "black":
        return drawn in BLACK
    if kind == "even":
        return drawn != 0 and drawn % 2 == 0
    if kind == "odd":
        return drawn != 0 and drawn % 2 == 1
    if kind == "low":
        return 1 <= drawn <= 18
    if kind == "high":
        return 19 <= drawn <= 36
    if kind == "zero":
        return drawn == 0
    return False


async def spin(
    session: AsyncSession, user: User, bet: float, kind: str, value: int | None = None
) -> dict:
    """Spin the wheel and settle the bet immediately."""
    kind = kind if kind in PAYOUTS else "red"
    await economy.debit(session, user, bet, TxType.BET, note=f"game roulette {kind}")

    drawn = random_0_36()
    won = resolve_bet(kind, value, drawn)
    raw = PAYOUTS[kind] if won else 0.0
    multiplier = house_multiplier(raw) if won else 0.0

    payout, net = await settle(session, user, bet, multiplier, GAME, f"roulette {kind}")

    state = GameState({"bet": bet, "kind": kind, "value": value, "drawn": drawn})
    await save_round(session, user, GAME, bet, state, status="finished", profit=net)

    return {
        "game": GAME,
        "drawn": drawn,
        "color": "green" if drawn == 0 else ("red" if drawn in RED else "black"),
        "kind": kind,
        "value": value,
        "won": won,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }


def random_0_36() -> int:
    import secrets

    return secrets.randbelow(37)