"""Wallet / economy service: atomic balance mutations with an audit trail."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.config import settings
from bot.core.db.models import TxType, User


class InsufficientFunds(Exception):
    pass


class NotEnoughBalance(InsufficientFunds):
    pass


def _round(value: float) -> float:
    """Round TON amounts to 6 decimals so floating point noise never shows."""
    return round(float(value) + 0.0, 6)


def validate_bet(balance: float, bet: float) -> str | None:
    """Return an error message, or None when the bet is acceptable."""
    from bot.core.config import settings as _settings

    if bet < _settings.MIN_BET:
        return f"Минимальная ставка: {_settings.MIN_BET}"
    if bet > _settings.MAX_BET:
        return f"Максимальная ставка: {_settings.MAX_BET}"
    if bet > balance:
        return "Недостаточно средств на балансе"
    return None


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    username: str | None = None,
    first_name: str | None = None,
    referred_by: int | None = None,
) -> User:
    user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
    if user is None:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            balance=settings.START_BALANCE_COINS,
            referral_code=_make_ref_code(telegram_id),
            referred_by=referred_by,
        )
        session.add(user)
        await session.flush()
        await log_tx(
            session, user, TxType.GIFT, settings.START_BALANCE_COINS, "welcome bonus"
        )
    else:
        changed = False
        if username and user.username != username:
            user.username = username
            changed = True
        if first_name and user.first_name != first_name:
            user.first_name = first_name
            changed = True
        if changed:
            await session.flush()
    return user


def _make_ref_code(telegram_id: int) -> str:
    import hashlib

    return hashlib.sha1(str(telegram_id).encode()).hexdigest()[:8].upper()


async def log_tx(
    session: AsyncSession,
    user: User,
    tx_type: TxType,
    amount: int,
    note: str | None = None,
) -> None:
    from bot.core.db.models import Transaction

    session.add(
        Transaction(
            user_id=user.id,
            type=tx_type,
            amount=amount,
            balance_after=user.balance,
            note=note,
        )
    )


async def credit(
    session: AsyncSession,
    user: User,
    amount: float,
    tx_type: TxType = TxType.WIN,
    note: str | None = None,
) -> float:
    """Add funds. Returns the new balance."""
    if amount <= 0:
        raise ValueError("credit amount must be positive")
    user.balance = _round(user.balance + amount)
    await session.flush()
    await log_tx(session, user, tx_type, amount, note)
    return user.balance


async def debit(
    session: AsyncSession,
    user: User,
    amount: float,
    tx_type: TxType = TxType.BET,
    note: str | None = None,
    allow_negative: bool = False,
) -> float:
    """Remove funds atomically. Raises NotEnoughBalance if the user cannot pay."""
    if amount < 0:
        raise ValueError("debit amount must be >= 0")
    if not allow_negative and user.balance < amount:
        raise NotEnoughBalance(f"need {amount}, have {user.balance}")
    user.balance = _round(user.balance - amount)
    await session.flush()
    await log_tx(session, user, tx_type, -amount, note)
    return user.balance


async def apply_profit(
    session: AsyncSession,
    user: User,
    bet: float,
    multiplier: float,
    tx_type: TxType = TxType.WIN,
    note: str | None = None,
) -> tuple[float, float]:
    """Settle a bet that was already debited.

    The stake has already been taken from the balance when the round started,
    so here we only add the payout.  ``net`` is the profit relative to the
    stake (payout - bet), which can be negative on a loss.
    """
    payout = _round(bet * multiplier)
    net = payout - bet
    user.balance = _round(user.balance + payout)
    await session.flush()
    await log_tx(session, user, tx_type, net, note)
    return payout, net
