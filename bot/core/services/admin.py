"""Admin operations: stats, user management, balance edits, case/drop editing."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import (
    Case,
    CaseItem,
    CaseOpen,
    GachaDrop,
    Setting,
    Transaction,
    TxType,
    User,
    Withdrawal,
)
from bot.core.services import economy


async def dashboard(session: AsyncSession) -> dict:
    """Aggregated statistics for the admin panel."""
    now = datetime.utcnow()
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(days=7)

    total_users = await session.scalar(select(func.count(User.id))) or 0
    new_users = (
        await session.scalar(
            select(func.count(User.id)).where(User.created_at >= day_ago)
        )
        or 0
    )
    banned = (
        await session.scalar(
            select(func.count(User.id)).where(User.is_banned.is_(True))
        )
        or 0
    )
    total_balance = await session.scalar(select(func.sum(User.balance))) or 0
    total_wagered = await session.scalar(select(func.sum(User.total_wagered))) or 0
    total_won = await session.scalar(select(func.sum(User.total_won))) or 0
    total_games = await session.scalar(select(func.sum(User.games_played))) or 0
    total_cases = await session.scalar(select(func.count(CaseOpen.id))) or 0

    wagered_day = (
        await session.scalar(
            select(func.sum(User.total_wagered)).where(User.last_seen >= day_ago)
        )
        or 0
    )
    won_day = (
        await session.scalar(
            select(func.sum(User.total_won)).where(User.last_seen >= day_ago)
        )
        or 0
    )

    house_profit = total_wagered - total_won

    recent_users = list(
        (
            await session.scalars(select(User).order_by(User.id.desc()).limit(10))
        ).all()
    )
    top_winners = list(
        (
            await session.scalars(
                select(User).order_by(User.total_won.desc()).limit(10)
            )
        ).all()
    )
    pending_withdrawals = (
        await session.scalar(
            select(func.count(Withdrawal.id)).where(Withdrawal.status == "pending")
        )
        or 0
    )

    return {
        "users": {
            "total": total_users,
            "new_24h": new_users,
            "banned": banned,
            "online": 0,
        },
        "money": {
            "total_balance": total_balance,
            "total_wagered": total_wagered,
            "total_won": total_won,
            "house_profit": house_profit,
            "wagered_24h": wagered_day,
            "won_24h": won_day,
            "profit_24h": wagered_day - won_day,
        },
        "activity": {
            "games_played": total_games,
            "cases_opened": total_cases,
            "pending_withdrawals": pending_withdrawals,
        },
        "recent_users": [
            {
                "id": u.id,
                "telegram_id": u.telegram_id,
                "username": u.username,
                "first_name": u.first_name,
                "balance": u.balance,
                "total_won": u.total_won,
                "total_wagered": u.total_wagered,
                "is_banned": u.is_banned,
                "created_at": u.created_at.isoformat() if u.created_at else None,
                "last_seen": u.last_seen.isoformat() if u.last_seen else None,
            }
            for u in recent_users
        ],
        "top_winners": [
            {
                "id": u.id,
                "telegram_id": u.telegram_id,
                "username": u.username,
                "total_won": u.total_won,
                "balance": u.balance,
            }
            for u in top_winners
        ],
    }


async def search_users(session: AsyncSession, query: str) -> list[User]:
    query = (query or "").strip()
    if not query:
        return []
    if query.lstrip("-").isdigit():
        tid = int(query)
        res = await session.scalars(
            select(User)
            .where((User.telegram_id == tid) | (User.id == tid))
            .limit(20)
        )
        return list(res.all())
    like = f"%{query}%"
    res = await session.scalars(
        select(User)
        .where(
            (User.username.ilike(like))
            | (User.first_name.ilike(like))
            | (User.referral_code.ilike(like))
        )
        .limit(20)
    )
    return list(res.all())


async def set_ban(
    session: AsyncSession, user: User, banned: bool, reason: str | None = None
) -> User:
    user.is_banned = banned
    user.ban_reason = reason if banned else None
    await session.flush()
    return user


async def change_balance(
    session: AsyncSession, user: User, amount: float, note: str = "admin"
) -> float:
    """Give (positive) or take (negative) balance from a user."""
    if amount > 0:
        await economy.credit(
            session, user, amount, TxType.ADMIN_CREDIT, note=note
        )
    elif amount < 0:
        await economy.debit(
            session,
            user,
            -amount,
            TxType.ADMIN_DEBIT,
            note=note,
            allow_negative=True,
        )
    await session.flush()
    return user.balance


async def user_detail(session: AsyncSession, user: User) -> dict:
    txs = list(
        (
            await session.scalars(
                select(Transaction)
                .where(Transaction.user_id == user.id)
                .order_by(Transaction.id.desc())
                .limit(30)
            )
        ).all()
    )
    opens = list(
        (
            await session.scalars(
                select(CaseOpen)
                .where(CaseOpen.user_id == user.id)
                .order_by(CaseOpen.id.desc())
                .limit(20)
            )
        ).all()
    )
    return {
        "id": user.id,
        "telegram_id": user.telegram_id,
        "username": user.username,
        "first_name": user.first_name,
        "balance": user.balance,
        "total_won": user.total_won,
        "total_wagered": user.total_wagered,
        "games_played": user.games_played,
        "cases_opened": user.cases_opened,
        "is_banned": user.is_banned,
        "ban_reason": user.ban_reason,
        "referral_code": user.referral_code,
        "referred_by": user.referred_by,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_seen": user.last_seen.isoformat() if user.last_seen else None,
        "transactions": [
            {
                "id": t.id,
                "type": t.type.value,
                "amount": t.amount,
                "balance_after": t.balance_after,
                "note": t.note,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in txs
        ],
        "case_opens": [
            {
                "prize_name": o.prize_name,
                "prize_value": o.prize_value,
                "price_paid": o.price_paid,
                "created_at": o.created_at.isoformat() if o.created_at else None,
            }
            for o in opens
        ],
    }


async def get_setting(session: AsyncSession, key: str, default: str = "") -> str:
    row = await session.get(Setting, key)
    return row.value if row else default


async def set_setting(session: AsyncSession, key: str, value: str) -> str:
    row = await session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    await session.flush()
    return value


async def upsert_case(
    session: AsyncSession, data: dict
) -> Case:
    """Create or update a case together with its items."""
    slug = str(data.get("slug") or "").strip().lower().replace(" ", "_")
    if not slug:
        raise ValueError("slug is required")

    case = await session.scalar(select(Case).where(Case.slug == slug))
    if case is None:
        case = Case(slug=slug)
        session.add(case)

    case.name = str(data.get("name") or slug)
    case.description = data.get("description") or ""
    case.price = max(0, int(data.get("price") or 0))
    case.is_free = bool(data.get("is_free", False))
    case.emoji = str(data.get("emoji") or "🎁")
    case.image = data.get("image") or None
    case.sort_order = int(data.get("sort_order") or 0)
    case.is_active = bool(data.get("is_active", True))

    items = data.get("items") or []
    if items:
        existing = {i.name: i for i in case.items}
        for it in items:
            chance = max(0.01, float(it.get("chance") or 1.0))
            name = str(it.get("name") or "Приз")
            obj = existing.pop(name, None)
            if obj is None:
                # attach through the relationship so SQLAlchemy fills in case_id
                obj = CaseItem(name=name)
                case.items.append(obj)
            obj.name = name
            obj.emoji = str(it.get("emoji") or "🎁")
            obj.image = it.get("image") or None
            obj.value = max(0, int(it.get("value") or 0))
            obj.chance = chance
            obj.is_rare = bool(it.get("is_rare", False))
            obj.sort_order = int(it.get("sort_order") or 0)
        # remove items that are no longer present
        for leftover in existing.values():
            case.items.remove(leftover)

    await session.flush()
    await session.refresh(case)
    return case


async def upsert_drop(session: AsyncSession, data: dict) -> GachaDrop:
    name = str(data.get("name") or "").strip()
    if not name:
        raise ValueError("name is required")
    row = await session.scalar(select(GachaDrop).where(GachaDrop.name == name))
    if row is None:
        row = GachaDrop(name=name)
        session.add(row)
    row.emoji = str(data.get("emoji") or "🗑")
    row.image = data.get("image") or None
    row.value = max(0, int(data.get("value") or 0))
    row.chance = max(0.01, float(data.get("chance") or 1.0))
    row.tier = str(data.get("tier") or "common")
    row.is_active = bool(data.get("is_active", True))
    await session.flush()
    return row


async def delete_drop(session: AsyncSession, drop_id: int) -> bool:
    row = await session.get(GachaDrop, drop_id)
    if row is None:
        return False
    await session.delete(row)
    await session.flush()
    return True


async def list_drops(session: AsyncSession) -> list[GachaDrop]:
    return list(
        (
            await session.scalars(select(GachaDrop).order_by(GachaDrop.chance.desc()))
        ).all()
    )


async def toggle_case(session: AsyncSession, case_id: int, active: bool) -> bool:
    case = await session.get(Case, case_id)
    if case is None:
        return False
    case.is_active = active
    await session.flush()
    return True
