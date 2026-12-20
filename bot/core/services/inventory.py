"""Player inventory: own a drop, sell it for TON or withdraw it as a gift.

Every NFT won in a case becomes a ``UserItem`` row.  A player can either:

* **sell** it — the TON value is credited straight to the balance;
* **withdraw** it — the item leaves the inventory and the casino gets a
  notification so it can be sent to the player.

The inventory is the source of truth — the case-open history is only a log.
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import CaseItem, CaseOpen, TxType, User, UserItem
from bot.core.services import economy

log = logging.getLogger(__name__)


class InventoryError(Exception):
    """Raised when an inventory action is not allowed."""


# The cheap drops can only be sold for TON — they are never handed out as a
# real gift.  Matching is done on the drop name, so it also covers the
# historic rows that were created before this rule existed.
SELL_ONLY_NAMES = {
    "0.05 ton", "0.10 ton", "0.15 ton", "0.30 ton", "0.60 ton", "0.90 ton",
    "1.50 ton", "3.00 ton", "4.50 ton",
    "мишка", "сердечко", "алмаз", "грамм",
}


def can_withdraw(name: str) -> bool:
    """Whether the drop may be taken out of the inventory as a real gift."""
    return (name or "").strip().lower() not in SELL_ONLY_NAMES


async def add_item(
    session: AsyncSession,
    user: User,
    name: str,
    emoji: str,
    image: str | None,
    value: float,
    item_id: int | None = None,
) -> UserItem:
    """Put a won drop into the player's inventory."""
    row = UserItem(
        user_id=user.id,
        item_id=item_id,
        name=name,
        emoji=emoji,
        image=image,
        value=round(float(value or 0), 6),
        status="owned",
    )
    session.add(row)
    await session.flush()
    return row


async def list_items(
    session: AsyncSession, user: User, limit: int = 100
) -> list[dict]:
    """The player's own drops, newest first."""
    rows = (
        await session.scalars(
            select(UserItem)
            .where(UserItem.user_id == user.id, UserItem.status == "owned")
            .order_by(UserItem.id.desc())
            .limit(limit)
        )
    ).all()

    out: list[dict] = []
    for r in rows:
        # group identical drops so the UI can show "x3"
        same = next(
            (o for o in out if o["name"] == r.name and o["status"] == "owned"),
            None,
        )
        if same is not None:
            same["count"] += 1
            same["ids"].append(r.id)
            continue
        out.append(
            {
                "id": r.id,
                "ids": [r.id],
                "name": r.name,
                "emoji": r.emoji,
                "image": r.image,
                "value": r.value,
                "count": 1,
                "status": r.status,
                "sell_only": not can_withdraw(r.name),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return out


async def get_item(session: AsyncSession, user: User, item_id: int) -> UserItem:
    row = await session.get(UserItem, item_id)
    if row is None or row.user_id != user.id:
        raise InventoryError("Предмет не найден")
    if row.status != "owned":
        raise InventoryError("Предмет уже использован")
    return row


async def sell_item(
    session: AsyncSession, user: User, item_id: int
) -> dict:
    """Sell a drop for its TON value and remove it from the inventory."""
    row = await get_item(session, user, item_id)

    await economy.credit(
        session,
        user,
        row.value,
        TxType.WIN,
        note=f"sold {row.name}",
    )
    row.status = "sold"
    row.resolved_at = datetime.utcnow()
    await session.flush()

    return {
        "id": row.id,
        "name": row.name,
        "value": row.value,
        "balance": user.balance,
    }


async def withdraw_item(
    session: AsyncSession, user: User, item_id: int
) -> dict:
    """Take a drop out of the inventory and queue it for the casino.

    The item is marked ``withdrawn`` straight away so the player cannot
    withdraw it twice; the casino then sends it manually.

    The cheap drops are sell-only: they can never be withdrawn.
    """
    row = await get_item(session, user, item_id)

    if not can_withdraw(row.name):
        raise InventoryError("Этот предмет можно только продать за TON")

    row.status = "withdrawn"
    row.resolved_at = datetime.utcnow()
    await session.flush()

    return {
        "id": row.id,
        "name": row.name,
        "emoji": row.emoji,
        "image": row.image,
        "value": row.value,
        "telegram_id": user.telegram_id,
        "username": user.username,
    }


async def backfill_from_history(session: AsyncSession) -> int:
    """Create inventory rows for older case opens that have none.

    Players who won before the inventory existed still own their drops.
    """
    already = await session.scalar(
        select(UserItem.id).where(UserItem.id.is_not(None)).limit(1)
    )
    if already is not None:
        return 0

    opens = (
        await session.scalars(
            select(CaseOpen)
            .where(CaseOpen.item_id.is_not(None))
            .order_by(CaseOpen.id)
        )
    ).all()

    items = {
        i.id: i for i in (await session.scalars(select(CaseItem))).all()
    }

    count = 0
    for op in opens:
        item = items.get(op.item_id)
        session.add(
            UserItem(
                user_id=op.user_id,
                item_id=op.item_id,
                name=op.prize_name or (item.name if item else "Подарок"),
                emoji=(item.emoji if item else "🎁"),
                image=op.prize_image or (item.image if item else None),
                value=op.prize_value,
                status="owned",
                created_at=op.created_at,
            )
        )
        count += 1

    if count:
        await session.flush()
        log.info("Backfilled %s inventory items from case history", count)
    return count
