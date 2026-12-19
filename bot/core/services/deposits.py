"""Deposits / top-ups: Telegram Stars, Telegram Gram, СБП and direct TON.

Flow
----
1. The web app calls ``POST /api/deposits/create`` with a method and an amount.
2. The server converts the amount into TON using the configured rate, creates a
   ``pending`` deposit row and returns what the player has to do next.
3. For Telegram Stars the client opens a Telegram invoice via
   ``sendInvoice`` — the bot receives ``pre_checkout_query`` and, after
   Telegram confirms the payment, credits the balance.
4. For Gram / СБП / TON the player pays manually and an admin confirms the
   deposit from the admin panel, which credits the balance.

Only the server decides how much TON a payment is worth, so the client can
never ask for a bigger credit than it paid for.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.config import settings
from bot.core.db.models import Deposit, TxType, User
from bot.core.services import economy

# --- payment methods ------------------------------------------------------- #
METHOD_STARS = "stars"
METHOD_GRAM = "gram"
METHOD_SBP = "sbp"
METHOD_TON = "ton"

METHODS = (METHOD_STARS, METHOD_GRAM, METHOD_SBP, METHOD_TON)

METHOD_LABELS = {
    METHOD_STARS: "Telegram Stars",
    METHOD_GRAM: "Telegram Gram",
    METHOD_SBP: "СБП",
    METHOD_TON: "TON",
}

# currency the player actually sends, and how many units make one TON
CURRENCY_UNITS_PER_TON = {
    METHOD_STARS: None,   # filled from settings at call time
    METHOD_GRAM: None,
    METHOD_SBP: None,
    METHOD_TON: None,
}


class DepositError(Exception):
    """Raised when a deposit request is not valid."""


@dataclass
class DepositQuote:
    """What the player will pay and what they will get."""

    method: str
    amount_ton: float          # TON credited to the balance
    paid_amount: float         # units of the source currency
    currency: str              # STAR / GRAM / RUB / TON
    bonus_percent: float
    bonus_ton: float

    @property
    def total_ton(self) -> float:
        return round(self.amount_ton + self.bonus_ton, 6)


def _rate_for(method: str) -> float:
    """How many TON one unit of the source currency buys."""
    if method == METHOD_STARS:
        return settings.STAR_RATE
    if method == METHOD_GRAM:
        return settings.GRAM_RATE
    if method == METHOD_SBP:
        # SBP is paid in roubles, so 1 TON costs SBP_RUB_PER_TON roubles
        return 1.0 / settings.SBP_RUB_PER_TON if settings.SBP_RUB_PER_TON else 0.0
    if method == METHOD_TON:
        return 1.0
    raise DepositError(f"unknown deposit method: {method}")


def _currency_for(method: str) -> str:
    return {
        METHOD_STARS: "STAR",
        METHOD_GRAM: "GRAM",
        METHOD_SBP: "RUB",
        METHOD_TON: "TON",
    }[method]


def _bonus_percent_for(method: str) -> float:
    base = settings.DEPOSIT_BONUS
    if method == METHOD_STARS:
        base += settings.STARS_BONUS_PERCENT
    elif method == METHOD_GRAM:
        base += settings.GRAM_BONUS_PERCENT
    elif method == METHOD_SBP:
        base += settings.SBP_BONUS_PERCENT
    return base


def quote(method: str, amount_ton: float) -> DepositQuote:
    """Convert a TON amount into the payment the player has to make."""
    if method not in METHODS:
        raise DepositError("Неподдерживаемый способ пополнения")
    amount_ton = round(float(amount_ton), 6)
    if amount_ton < settings.MIN_DEPOSIT:
        raise DepositError(f"Минимальная сумма пополнения: {settings.MIN_DEPOSIT} TON")
    if amount_ton > settings.MAX_DEPOSIT:
        raise DepositError(f"Максимальная сумма пополнения: {settings.MAX_DEPOSIT} TON")

    rate = _rate_for(method)
    if rate <= 0:
        raise DepositError("Способ пополнения временно недоступен")

    paid = amount_ton / rate
    # Stars and Gram are integers; roubles are rounded up to whole units
    if method in (METHOD_STARS, METHOD_GRAM):
        paid = math.ceil(paid)
    elif method == METHOD_SBP:
        paid = math.ceil(paid)

    bonus_percent = _bonus_percent_for(method)
    bonus_ton = round(amount_ton * bonus_percent / 100.0, 6)

    return DepositQuote(
        method=method,
        amount_ton=amount_ton,
        paid_amount=float(paid),
        currency=_currency_for(method),
        bonus_percent=bonus_percent,
        bonus_ton=bonus_ton,
    )


async def create_deposit(
    session: AsyncSession,
    user: User,
    method: str,
    amount_ton: float,
    payload: dict | None = None,
) -> Deposit:
    """Create a pending deposit and return it."""
    q = quote(method, amount_ton)
    dep = Deposit(
        user_id=user.id,
        method=q.method,
        amount=q.amount_ton,
        paid_amount=q.paid_amount,
        paid_currency=q.currency,
        bonus=q.bonus_ton,
        status="pending",
        payload=json.dumps(payload, ensure_ascii=False) if payload else None,
    )
    session.add(dep)
    await session.flush()
    return dep


async def get_deposit(session: AsyncSession, deposit_id: int) -> Deposit | None:
    return await session.get(Deposit, deposit_id)


async def list_deposits(
    session: AsyncSession,
    user: User | None = None,
    status: str | None = None,
) -> list[Deposit]:
    stmt = select(Deposit).order_by(Deposit.id.desc())
    if user is not None:
        stmt = stmt.where(Deposit.user_id == user.id)
    if status:
        stmt = stmt.where(Deposit.status == status)
    return list(await session.scalars(stmt))


async def credit_deposit(
    session: AsyncSession,
    deposit: Deposit,
    admin_note: str = "",
) -> Deposit:
    """Mark a deposit as paid and credit the TON to the balance."""
    if deposit.status == "credited":
        return deposit

    user = await session.get(User, deposit.user_id)
    if user is None:
        raise DepositError("Пользователь не найден")

    total = round(deposit.amount + (deposit.bonus or 0.0), 6)
    await economy.credit(
        session,
        user,
        total,
        TxType.DEPOSIT,
        note=f"deposit #{deposit.id} via {deposit.method}",
    )
    deposit.status = "credited"
    deposit.admin_note = admin_note or deposit.admin_note
    deposit.credited_at = __import__("datetime").datetime.utcnow()
    await session.flush()
    return deposit


async def reject_deposit(
    session: AsyncSession, deposit: Deposit, admin_note: str = ""
) -> Deposit:
    deposit.status = "rejected"
    if admin_note:
        deposit.admin_note = admin_note
    await session.flush()
    return deposit


def payment_instructions(method: str, q: DepositQuote) -> dict:
    """What the player must do to complete the top-up."""
    if method == METHOD_STARS:
        return {
            "kind": "stars_invoice",
            "title": "Пополнение NoSaler Casino",
            "description": f"{q.amount_ton} TON за {int(q.paid_amount)} ⭐",
            "currency": "XTR",
            "amount": int(q.paid_amount),
            "note": "Telegram Stars списываются прямо в Telegram.",
        }
    if method == METHOD_GRAM:
        return {
            "kind": "manual",
            "title": "Telegram Gram",
            "description": f"Отправьте {int(q.paid_amount)} грамм в @noplayrobot",
            "currency": "GRAM",
            "amount": int(q.paid_amount),
            "note": "После отправки админ подтвердит пополнение.",
        }
    if method == METHOD_SBP:
        phone = settings.SBP_PHONE
        amount_rub = int(q.paid_amount)
        return {
            "kind": "sbp_qr",
            "title": "Оплата по QR",
            "description": (
                f"Отсканируйте QR-код или откройте ссылку — "
                f"{amount_rub} ₽ через СБП в {settings.SBP_BANK or 'банке'}."
            ),
            "currency": "RUB",
            "amount": amount_rub,
            "phone": phone,
            "bank": settings.SBP_BANK,
            "holder": settings.SBP_HOLDER,
            "qr_payload": sbp_qr_payload(phone, amount_rub),
            "note": "После оплаты админ подтвердит пополнение.",
        }
    return {
        "kind": "manual",
        "title": "TON",
        "description": f"Отправьте {q.amount_ton} TON на кошелёк {settings.WALLET}",
        "currency": "TON",
        "amount": q.amount_ton,
        "wallet": settings.WALLET,
        "note": "После перевода админ подтвердит пополнение.",
    }


def sbp_qr_payload(phone: str, amount_rub: int) -> str:
    """Payment URL that opens the СБП app with the amount pre-filled.

    The URL scheme is the one used by Russian bank apps: a phone number in the
    path and the sum as a query parameter.  Players scan the QR inside their
    banking app and the transfer opens with everything filled in.
    """
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if not digits:
        # Fall back to a plain transfer instruction if no phone is configured.
        return f"https://qr.nspk.ru/pay?amount={amount_rub}"
    if digits.startswith("8"):
        digits = "7" + digits[1:]
    elif digits.startswith("9"):
        digits = "7" + digits
    return f"https://qr.nspk.ru/pay?phone={digits}&amount={amount_rub}"
