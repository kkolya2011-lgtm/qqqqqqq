"""SQLAlchemy ORM models for the casino."""
from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class TxType(str, enum.Enum):
    DEPOSIT = "deposit"
    WITHDRAW = "withdraw"
    BET = "bet"
    WIN = "win"
    REFUND = "refund"
    GIFT = "gift"
    ADMIN_CREDIT = "admin_credit"
    ADMIN_DEBIT = "admin_debit"
    FREE_CASE = "free_case"
    DAILY_BONUS = "daily_bonus"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # Balances are fractional TON, so they are stored with 6 decimals.
    balance: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    total_won: Mapped[float] = mapped_column(Float, default=0.0)
    total_wagered: Mapped[float] = mapped_column(Float, default=0.0)
    games_played: Mapped[int] = mapped_column(Integer, default=0)
    cases_opened: Mapped[int] = mapped_column(Integer, default=0)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    ban_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    referral_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    referred_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Transaction(Base):
    """Every balance movement is recorded here (audit trail)."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[TxType] = mapped_column(Enum(TxType), index=True)
    amount: Mapped[float] = mapped_column(Float)              # signed TON
    balance_after: Mapped[float] = mapped_column(Float)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    user: Mapped[User] = relationship(back_populates="transactions")


class Case(Base):
    """A case (gacha container)."""

    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[float] = mapped_column(Float, default=0.0)       # 0 == free
    is_free: Mapped[bool] = mapped_column(Boolean, default=False)
    emoji: Mapped[str] = mapped_column(String(16), default="🎁")
    image: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    items: Mapped[list["CaseItem"]] = relationship(
        back_populates="case", cascade="all, delete-orphan", lazy="selectin"
    )


class CaseItem(Base):
    """One prize inside a case with its drop probability (in percent)."""

    __tablename__ = "case_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    emoji: Mapped[str] = mapped_column(String(16), default="💎")
    image: Mapped[str | None] = mapped_column(String(512), nullable=True)
    value: Mapped[float] = mapped_column(Float, default=0.0)       # payout in TON
    chance: Mapped[float] = mapped_column(Float, default=10.0)     # 7..10 for big cases
    weight: Mapped[int] = mapped_column(Integer, default=100)      # internal weight
    is_rare: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    case: Mapped[Case] = relationship(back_populates="items")


class CaseOpen(Base):
    """History of a case opening."""

    __tablename__ = "case_opens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    item_id: Mapped[int | None] = mapped_column(ForeignKey("case_items.id"), nullable=True)
    prize_name: Mapped[str] = mapped_column(String(128), default="")
    prize_image: Mapped[str | None] = mapped_column(String(512), nullable=True)
    prize_value: Mapped[float] = mapped_column(Float, default=0.0)
    price_paid: Mapped[float] = mapped_column(Float, default=0.0)
    seed: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class UserItem(Base):
    """A single drop in the player's inventory.

    Every NFT a player wins becomes one row here, so it can be sold for TON
    or withdrawn as a gift.  ``status`` moves through
    ``owned`` -> ``sold`` / ``withdrawn``.
    """

    __tablename__ = "user_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("case_items.id"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(128), default="")
    emoji: Mapped[str] = mapped_column(String(16), default="🎁")
    image: Mapped[str | None] = mapped_column(String(512), nullable=True)
    value: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="owned", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GameRound(Base):
    """State of an active or finished game round (mines, rocket, upgrader...)."""

    __tablename__ = "game_rounds"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    game: Mapped[str] = mapped_column(String(32), index=True)
    bet: Mapped[float] = mapped_column(Float, default=0.0)
    state: Mapped[str] = mapped_column(Text, default="{}")   # json payload
    status: Mapped[str] = mapped_column(String(16), default="active", index=True)
    profit: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )


class DailyBonus(Base):
    __tablename__ = "daily_bonuses"
    __table_args__ = (UniqueConstraint("user_id", "kind", name="uq_daily_kind_user"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32), default="daily")   # daily | free_case
    claimed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    next_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class Setting(Base):
    """Key/value runtime settings editable from the admin panel."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )


class PromoCode(Base):
    """A promo code that credits TON to a player's balance.

    ``max_uses`` is the total number of redemptions (0 == unlimited) and
    ``expires_at`` is the moment the code stops working (NULL == forever).
    """

    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    max_uses: Mapped[int] = mapped_column(Integer, default=0)     # 0 == unlimited
    uses: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # NULL means the code never expires.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PromoUse(Base):
    """One redemption of a promo code by one player.

    The unique pair (promo_id, user_id) makes a promo code work only once per
    player, even when the code itself allows many redemptions.
    """

    __tablename__ = "promo_uses"
    __table_args__ = (
        UniqueConstraint("promo_id", "user_id", name="uq_promo_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    promo_id: Mapped[int] = mapped_column(ForeignKey("promo_codes.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Withdrawal(Base):
    __tablename__ = "withdrawals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[float] = mapped_column(Float)
    method: Mapped[str] = mapped_column(String(32), default="TON")
    destination: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Deposit(Base):
    """A top-up request.

    ``method`` is one of:
      * ``stars``  — Telegram Stars, paid inside Telegram
      * ``gram``   — Telegram Gram
      * ``sbp``    — СБП (bank card / QR), paid manually to the casino wallet
      * ``ton``    — direct TON transfer to the casino wallet

    ``amount`` is always in TON (the credited currency).  ``paid_amount`` and
    ``paid_currency`` keep the original amount the player sent.
    """

    __tablename__ = "deposits"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    method: Mapped[str] = mapped_column(String(16), index=True)
    amount: Mapped[float] = mapped_column(Float)            # TON credited
    paid_amount: Mapped[float] = mapped_column(Float)       # what was sent
    paid_currency: Mapped[str] = mapped_column(String(16), default="TON")
    bonus: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_note: Mapped[str | None] = mapped_column(String(256), nullable=True)
    # Hash of the incoming TON transfer, used to detect the payment
    # automatically instead of waiting for an admin to confirm it.
    tx_hash: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    credited_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GachaDrop(Base):
    """Global free-case drop pool (the "говнодроп" / trash tier)."""

    __tablename__ = "gacha_drops"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    emoji: Mapped[str] = mapped_column(String(16), default="🗑")
    image: Mapped[str | None] = mapped_column(String(512), nullable=True)
    value: Mapped[float] = mapped_column(Float, default=0.0)
    chance: Mapped[float] = mapped_column(Float, default=10.0)
    tier: Mapped[str] = mapped_column(String(16), default="trash")  # trash|common|rare|epic|legend
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Broadcast(Base):
    """One mass mailing to every player.

    The row is written when the admin confirms the mailing, so the history
    shows what was sent, when it went out and how many players received it.
    """

    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger, default=0)
    text: Mapped[str] = mapped_column(Text)
    total: Mapped[int] = mapped_column(Integer, default=0)        # recipients
    sent: Mapped[int] = mapped_column(Integer, default=0)        # delivered
    skipped: Mapped[int] = mapped_column(Integer, default=0)     # blocked / failed
    status: Mapped[str] = mapped_column(String(16), default="sent", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
