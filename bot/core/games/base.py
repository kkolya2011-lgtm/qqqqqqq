"""Game base classes and shared helpers."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.config import settings
from bot.core.db.models import GameRound, TxType, User
from bot.core.services import economy


@dataclass
class GameState:
    """Serializable state of an in-progress round."""

    data: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(self.data, ensure_ascii=False)

    @staticmethod
    def from_json(raw: str | None) -> "GameState":
        if not raw:
            return GameState()
        try:
            return GameState(data=json.loads(raw))
        except (ValueError, TypeError):
            return GameState()


def validate_bet(balance: float, bet: float) -> str | None:
    """Return an error message, or None when the bet is acceptable."""
    if bet < settings.MIN_BET:
        return f"Минимальная ставка: {settings.MIN_BET}"
    if bet > settings.MAX_BET:
        return f"Максимальная ставка: {settings.MAX_BET}"
    if bet > balance:
        return "Недостаточно средств на балансе"
    return None


def house_multiplier(multiplier: float) -> float:
    """Apply the configured house edge to a raw multiplier."""
    return round(multiplier * (1.0 - settings.HOUSE_EDGE), 4)


async def load_round(session: AsyncSession, user: User, game: str) -> GameRound | None:
    """Return the newest round for this user+game, whatever its status.

    The client always refers to the round it just started, so we look for the
    most recent one instead of filtering on ``status == 'active'``.
    """
    from sqlalchemy import select

    await session.flush()
    return await session.scalar(
        select(GameRound)
        .where(GameRound.user_id == user.id, GameRound.game == game)
        .order_by(GameRound.id.desc())
        .limit(1)
    )


async def save_round(
    session: AsyncSession,
    user: User,
    game: str,
    bet: float,
    state: GameState,
    status: str = "active",
    profit: int = 0,
    round_id: int | None = None,
) -> GameRound:
    if round_id:
        row = await session.get(GameRound, round_id)
        assert row is not None
        row.state = state.to_json()
        row.status = status
        row.profit = profit
        row.updated_at = datetime.utcnow()
    else:
        row = GameRound(
            user_id=user.id,
            game=game,
            bet=bet,
            state=state.to_json(),
            status=status,
            profit=profit,
        )
        session.add(row)
    await session.flush()
    return row


async def settle(
    session: AsyncSession,
    user: User,
    bet: float,
    multiplier: float,
    game: str,
    note: str | None = None,
) -> tuple[int, int]:
    """Settle a round and return (payout, net_profit)."""
    payout, net = await economy.apply_profit(
        session, user, bet, multiplier, TxType.WIN, note or f"game {game}"
    )
    user.total_wagered = (user.total_wagered or 0) + bet
    user.games_played = (user.games_played or 0) + 1
    await session.flush()
    return payout, net
