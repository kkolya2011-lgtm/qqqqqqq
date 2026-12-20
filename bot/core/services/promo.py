"""Promo codes: admin management and player redemption.

The service owns everything about ``promo_codes``:

  * creating, listing and deactivating codes for the admin panel,
  * redeeming a code for a player and crediting TON to their balance.

Redemption credits the balance through :func:`bot.core.services.economy.credit`
inside the same transaction, so the money and the usage counter move together.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import PromoCode, PromoUse, TxType, User
from bot.core.services import economy


class PromoError(Exception):
    """Raised when a promo code cannot be created or changed."""


def normalize_code(code: str) -> str:
    """Promo codes are case-insensitive, so they are stored upper-case."""
    return (code or "").strip().upper()


def _now() -> datetime:
    return datetime.utcnow()


async def create_promo(
    session: AsyncSession,
    code: str,
    amount: float,
    max_uses: int = 0,
    valid_days: int = 0,
    is_active: bool = True,
) -> PromoCode:
    """Create a new promo code.

    ``max_uses`` of 0 means unlimited redemptions, ``valid_days`` of 0 means the
    code never expires.  Raises :class:`PromoError` when the code already
    exists or the arguments are invalid.
    """
    code = normalize_code(code)
    if not code:
        raise PromoError("Код не может быть пустым")
    if len(code) > 64:
        raise PromoError("Код слишком длинный (максимум 64 символа)")
    if amount <= 0:
        raise PromoError("Сумма должна быть больше нуля")
    if max_uses < 0:
        raise PromoError("Лимит использований не может быть отрицательным")
    if valid_days < 0:
        raise PromoError("Срок действия не может быть отрицательным")

    existing = await session.scalar(select(PromoCode).where(PromoCode.code == code))
    if existing is not None:
        raise PromoError(f"Промокод {code} уже существует")

    expires_at = (_now() + timedelta(days=valid_days)) if valid_days else None
    promo = PromoCode(
        code=code,
        amount=float(amount),
        max_uses=int(max_uses),
        uses=0,
        is_active=bool(is_active),
        expires_at=expires_at,
    )
    session.add(promo)
    try:
        await session.flush()
    except IntegrityError as exc:
        # Another admin created the same code in parallel.
        await session.rollback()
        raise PromoError(f"Промокод {code} уже существует") from exc
    return promo


async def get_promo(session: AsyncSession, code: str) -> PromoCode | None:
    """Find a promo code by its (case-insensitive) code."""
    return await session.scalar(
        select(PromoCode).where(PromoCode.code == normalize_code(code))
    )


async def list_promos(
    session: AsyncSession, only_active: bool = False, limit: int = 100
) -> list[PromoCode]:
    """All promo codes, newest first."""
    stmt = select(PromoCode).order_by(PromoCode.id.desc())
    if only_active:
        stmt = stmt.where(PromoCode.is_active.is_(True))
    return list((await session.scalars(stmt.limit(limit))).all())


async def deactivate_promo(session: AsyncSession, code: str) -> PromoCode | None:
    """Switch a promo code off. Returns None when the code is unknown."""
    promo = await get_promo(session, code)
    if promo is None:
        return None
    promo.is_active = False
    await session.flush()
    return promo


async def activate_promo(session: AsyncSession, code: str) -> PromoCode | None:
    """Switch a promo code back on. Returns None when the code is unknown."""
    promo = await get_promo(session, code)
    if promo is None:
        return None
    promo.is_active = True
    await session.flush()
    return promo


def promo_state(promo: PromoCode) -> str:
    """Human readable state of a promo code: active / expired / used up / off."""
    if not promo.is_active:
        return "off"
    if promo.expires_at and promo.expires_at <= _now():
        return "expired"
    if promo.max_uses and promo.uses >= promo.max_uses:
        return "used_up"
    return "active"


def promo_payload(promo: PromoCode) -> dict:
    """Serialise a promo code for the admin API."""
    return {
        "id": promo.id,
        "code": promo.code,
        "amount": promo.amount,
        "max_uses": promo.max_uses,
        "uses": promo.uses,
        "is_active": promo.is_active,
        "expires_at": promo.expires_at.isoformat() if promo.expires_at else None,
        "created_at": promo.created_at.isoformat() if promo.created_at else None,
        "state": promo_state(promo),
    }


async def redeem(session: AsyncSession, user: User, code: str) -> dict:
    """Redeem a promo code and credit the player's balance.

    The code must be active, not expired, not exhausted and not used by this
    player before.  The credit and the usage counter are written in one
    transaction, so a failure never leaves a half-redeemed code behind.
    """
    code = normalize_code(code)
    if not code:
        return {"ok": False, "error": "Пустой промокод"}

    promo = await session.scalar(select(PromoCode).where(PromoCode.code == code))
    if promo is None:
        return {"ok": False, "error": "Промокод не найден"}
    if not promo.is_active:
        return {"ok": False, "error": "Промокод больше не действует"}
    if promo.expires_at and promo.expires_at <= _now():
        return {"ok": False, "error": "Срок действия промокода истёк"}
    if promo.max_uses and promo.uses >= promo.max_uses:
        return {"ok": False, "error": "Промокод уже исчерпан"}

    already = await session.scalar(
        select(PromoUse).where(
            PromoUse.promo_id == promo.id, PromoUse.user_id == user.id
        )
    )
    if already is not None:
        return {"ok": False, "error": "Вы уже использовали этот промокод"}

    promo.uses += 1
    session.add(
        PromoUse(promo_id=promo.id, user_id=user.id, amount=promo.amount)
    )
    await economy.credit(
        session, user, promo.amount, TxType.GIFT, note=f"promo {code}"
    )
    await session.flush()
    return {"ok": True, "amount": promo.amount, "balance": user.balance}


async def usage_count(session: AsyncSession, promo_id: int) -> int:
    """How many players redeemed the given promo code."""
    return (
        await session.scalar(
            select(func.count(PromoUse.id)).where(PromoUse.promo_id == promo_id)
        )
        or 0
    )
