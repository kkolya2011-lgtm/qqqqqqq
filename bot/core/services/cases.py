"""Case / gacha service: opening cases, weighted drops, free-case cooldown."""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.config import settings
from bot.core.db.models import (
    Case,
    CaseItem,
    CaseOpen,
    DailyBonus,
    GachaDrop,
    TxType,
    User,
)
from bot.core.services import economy


@dataclass
class OpenResult:
    item_name: str
    item_emoji: str
    item_image: str | None
    value: int
    is_rare: bool
    seed: str
    case_name: str
    was_free: bool


class CaseCooldown(Exception):
    """Raised when the free case is not available yet."""

    def __init__(self, seconds_left: int) -> None:
        super().__init__(f"cooldown {seconds_left}s")
        self.seconds_left = seconds_left


class NoCases(Exception):
    pass


async def list_cases(session: AsyncSession, only_active: bool = True) -> list[Case]:
    stmt = select(Case).order_by(Case.sort_order, Case.id)
    if only_active:
        stmt = stmt.where(Case.is_active.is_(True))
    return list(await session.scalars(stmt))


async def get_case(session: AsyncSession, slug: str) -> Case | None:
    return await session.scalar(select(Case).where(Case.slug == slug))


def _pick_weighted(items: list[dict]) -> dict:
    """Weighted random pick using explicit chance percentages.

    Items with a 0 % chance are shown in the case but never drawn — they are
    the "disabled" tier the admin can switch on later.
    """
    drawable = [i for i in items if float(i.get("chance") or 0) > 0]
    if not drawable:
        return items[0]
    total = sum(float(i["chance"]) for i in drawable)
    if total <= 0:
        return drawable[0]
    roll = secrets.randbelow(10_000) / 100.0
    acc = 0.0
    for item in drawable:
        acc += float(item["chance"]) / total * 100.0
        if roll <= acc:
            return item
    return drawable[-1]


async def _pool_drops(session: AsyncSession) -> list[dict]:
    rows = (
        await session.scalars(
            select(GachaDrop).where(GachaDrop.is_active.is_(True))
        )
    ).all()
    return [
        {
            "name": d.name,
            "emoji": d.emoji,
            "image": d.image,
            "value": d.value,
            "chance": d.chance,
        }
        for d in rows
    ]


async def open_case(
    session: AsyncSession,
    user: User,
    case: Case,
    force_free: bool = False,
) -> OpenResult:
    """Open a case for a user, debiting the price and paying out the drop."""
    if case.is_free and not force_free:
        await _check_free_cooldown(session, user)

    price = 0.0 if case.is_free else float(case.price)
    if price > 0:
        await economy.debit(
            session, user, price, TxType.BET, note=f"case {case.slug}"
        )

    # Both free and paid cases draw from their own item table, so the free
    # case shows exactly the chances listed on its card.  The global drop
    # pool is only a fallback for a free case that has no items yet.
    items = [
        {
            "name": i.name,
            "emoji": i.emoji,
            "image": i.image,
            "value": i.value,
            "chance": i.chance,
            "id": i.id,
        }
        for i in case.items
    ]
    if items:
        picked = _pick_weighted(items)
        item_id = picked.get("id")
    elif case.is_free:
        pool = await _pool_drops(session)
        if not pool:
            # No pool yet — fall back to the plainest NFT prize.
            pool = [
                {
                    "name": "Грамм",
                    "emoji": "💠",
                    "image": "/webapp/img/bear.png",
                    "value": 0.30,
                    "chance": 100.0,
                }
            ]
        picked = _pick_weighted(pool)
        item_id = None
    else:
        raise NoCases(f"case {case.slug} has no items")

    value = round(float(picked["value"]), 6)
    seed = secrets.token_hex(8)

    if value > 0:
        await economy.credit(
            session, user, value, TxType.WIN, note=f"case {case.slug}: {picked['name']}"
        )
    user.cases_opened = (user.cases_opened or 0) + 1
    user.total_won = round((user.total_won or 0) + value, 6)

    # Every drop goes into the player's inventory so it can be sold or
    # withdrawn later.
    from bot.core.services import inventory as inventory_service

    await inventory_service.add_item(
        session,
        user,
        name=picked["name"],
        emoji=picked.get("emoji") or "🎁",
        image=picked.get("image"),
        value=value,
        item_id=picked.get("id"),
    )

    session.add(
        CaseOpen(
            user_id=user.id,
            case_id=case.id,
            item_id=item_id,
            prize_name=picked["name"],
            prize_image=picked.get("image"),
            prize_value=value,
            price_paid=price,
            seed=seed,
        )
    )

    if case.is_free and not force_free:
        await _grant_free_cooldown(session, user)

    await session.flush()
    # "rare" means a big multiplier against the price that was paid
    reference = price if price > 0 else max(value, 0.01)
    return OpenResult(
        item_name=picked["name"],
        item_emoji=picked["emoji"],
        item_image=picked.get("image"),
        value=value,
        is_rare=value >= reference * 3,
        seed=seed,
        case_name=case.name,
        was_free=case.is_free,
    )


async def _check_free_cooldown(session: AsyncSession, user: User) -> None:
    row = await session.scalar(
        select(DailyBonus).where(
            DailyBonus.user_id == user.id, DailyBonus.kind == "free_case"
        )
    )
    if row is None:
        return
    now = datetime.utcnow()
    if now >= row.next_at:
        return
    left = int((row.next_at - now).total_seconds())
    raise CaseCooldown(left)


async def _grant_free_cooldown(session: AsyncSession, user: User) -> None:
    now = datetime.utcnow()
    next_at = now + timedelta(hours=settings.FREE_CASE_COOLDOWN_HOURS)
    row = await session.scalar(
        select(DailyBonus).where(
            DailyBonus.user_id == user.id, DailyBonus.kind == "free_case"
        )
    )
    if row is None:
        session.add(
            DailyBonus(user_id=user.id, kind="free_case", claimed_at=now, next_at=next_at)
        )
    else:
        row.claimed_at = now
        row.next_at = next_at


async def free_case_status(session: AsyncSession, user: User) -> dict:
    """Return whether the free case is ready and how long is left."""
    row = await session.scalar(
        select(DailyBonus).where(
            DailyBonus.user_id == user.id, DailyBonus.kind == "free_case"
        )
    )
    now = datetime.utcnow()
    if row is None:
        return {"available": True, "seconds_left": 0}
    left = int((row.next_at - now).total_seconds())
    if left <= 0:
        return {"available": True, "seconds_left": 0}
    return {"available": False, "seconds_left": left}


async def case_open_history(
    session: AsyncSession, user_id: int, limit: int = 20
) -> list[CaseOpen]:
    stmt = (
        select(CaseOpen)
        .where(CaseOpen.user_id == user_id)
        .order_by(CaseOpen.id.desc())
        .limit(limit)
    )
    return list(await session.scalars(stmt))
