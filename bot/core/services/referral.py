"""Referral program, promo codes, inventory and withdrawals."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import (
    CaseItem,
    CaseOpen,
    PromoCode,
    TxType,
    User,
    Withdrawal,
)
from bot.core.services import economy


async def apply_referral(session: AsyncSession, user: User, code: str) -> dict:
    """Bind the user to a referrer. Only works once and only for new users."""
    code = (code or "").strip().upper()
    if not code:
        return {"ok": False, "error": "Пустой код"}

    if user.referred_by:
        return {"ok": False, "error": "Реферальный код уже использован"}

    if code == user.referral_code:
        return {"ok": False, "error": "Нельзя пригласить самого себя"}

    referrer = await session.scalar(
        select(User).where(User.referral_code == code)
    )
    if referrer is None:
        return {"ok": False, "error": "Реферальный код не найден"}
    if referrer.id == user.id:
        return {"ok": False, "error": "Нельзя пригласить самого себя"}

    user.referred_by = referrer.id
    await session.flush()
    return {"ok": True, "referrer": referrer.referral_code}


async def referral_stats(session: AsyncSession, user: User) -> dict:
    """How many people this user invited and how much they earned."""
    invited = (
        await session.scalar(
            select(func.count(User.id)).where(User.referred_by == user.id)
        )
        or 0
    )
    earned = (
        await session.scalar(
            select(func.coalesce(func.sum(User.total_won), 0)).where(
                User.referred_by == user.id
            )
        )
        or 0
    )
    return {"invited": invited, "earned": earned}


async def redeem_promo(session: AsyncSession, user: User, code: str) -> dict:
    """Redeem a promo code and credit the balance."""
    code = (code or "").strip().upper()
    if not code:
        return {"ok": False, "error": "Пустой промокод"}

    promo = await session.scalar(select(PromoCode).where(PromoCode.code == code))
    if promo is None or not promo.is_active:
        return {"ok": False, "error": "Промокод не найден или больше не действует"}
    if promo.max_uses and promo.uses >= promo.max_uses:
        return {"ok": False, "error": "Промокод уже исчерпан"}

    promo.uses += 1
    await economy.credit(
        session, user, promo.amount, TxType.GIFT, note=f"promo {code}"
    )
    await session.flush()
    return {"ok": True, "amount": promo.amount, "balance": user.balance}


async def inventory(
    session: AsyncSession, user: User, limit: int = 50
) -> list[dict]:
    """NFT items the user won, grouped by item."""
    rows = (
        await session.execute(
            select(
                CaseItem.name,
                CaseItem.emoji,
                CaseItem.image,
                CaseItem.value,
                func.count(CaseOpen.id).label("cnt"),
                func.max(CaseOpen.created_at).label("last"),
            )
            .join(CaseItem, CaseOpen.item_id == CaseItem.id)
            .where(CaseOpen.user_id == user.id)
            .group_by(CaseItem.id)
            .order_by(func.max(CaseOpen.created_at).desc())
            .limit(limit)
        )
    ).all()

    return [
        {
            "name": r.name,
            "emoji": r.emoji,
            "image": r.image,
            "value": r.value,
            "count": r.cnt,
            "last": r.last.isoformat() if r.last else None,
        }
        for r in rows
    ]


async def create_withdrawal(
    session: AsyncSession, user: User, amount: int, destination: str
) -> Withdrawal:
    """Queue a payout request. The balance is debited immediately."""
    if amount <= 0:
        raise ValueError("Сумма должна быть больше нуля")
    if amount > user.balance:
        raise ValueError("Недостаточно средств")

    await economy.debit(
        session, user, amount, TxType.WITHDRAW, note=f"withdraw {destination}"
    )
    row = Withdrawal(
        user_id=user.id,
        amount=amount,
        method="TON",
        destination=destination,
        status="pending",
    )
    session.add(row)
    await session.flush()
    return row
