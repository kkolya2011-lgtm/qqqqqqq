"""Automatic payment verification.

Stars are confirmed by Telegram itself (the ``successful_payment`` update),
so nothing has to be polled.  A direct TON transfer, however, is just a
transaction on the blockchain — so the wallet is watched for incoming
transfers and any pending TON deposit whose amount matches gets credited
without an admin pressing a button.

СБП is a bank transfer that never touches the blockchain, so it is confirmed
by an admin (the QR code tells the player who to pay).

Run as part of the app:  from bot.core.services import auto_payments
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select

from bot.core.config import settings
from bot.core.db.models import Deposit, User
from bot.core.db.session import SessionLocal
from bot.core.services import deposits as deposit_service

log = logging.getLogger(__name__)

# Public TON API — no key needed for the endpoints used here.
TON_API = "https://tonapi.io"

# How often the wallet is polled.
POLL_SECONDS = 60

# A transfer must be at least this old, so it cannot be a transaction that
# was already matched to another deposit.
MIN_AGE_SECONDS = 20

# Tolerance when matching an incoming amount (0.01 TON).
AMOUNT_TOLERANCE = 0.011


def _normalise(amount: float) -> float:
    return round(float(amount), 4)


async def _fetch_incoming(wallet: str, since: datetime) -> list[dict]:
    """Incoming transfers to the wallet.

    Uses the public ``tonapi.io`` account-events feed: every event carries a
    list of actions, and a ``TonTransfer`` action describes one incoming
    transfer (amount in nanotons plus the comment).
    """
    url = f"{TON_API}/v2/accounts/{wallet}/events"
    params = {"limit": 50}
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        log.warning("TON API request failed: %s", exc)
        return []

    out: list[dict] = []
    for event in data.get("events", []) or []:
        ts = event.get("timestamp")
        if ts:
            when = datetime.fromtimestamp(ts, tz=timezone.utc)
            if when < since:
                continue
        for action in event.get("actions", []) or []:
            if action.get("type") != "TonTransfer":
                continue
            transfer = action.get("TonTransfer") or {}
            recipient = (transfer.get("recipient") or {}).get("address", "")
            amount = (transfer.get("amount") or 0) / 1_000_000_000  # nanotons -> TON
            out.append(
                {
                    "hash": event.get("event_id") or "",
                    "amount": amount,
                    "comment": transfer.get("comment") or "",
                    "recipient": recipient,
                }
            )
    return out


def _comment_deposit_id(comment: str) -> int | None:
    """Read a deposit id from the transfer comment (``#123``)."""
    digits = "".join(ch for ch in comment if ch.isdigit())
    return int(digits) if digits else None


async def check_once() -> list[int]:
    """Look for payments that match a pending deposit and credit them.

    Returns the ids of the deposits that were credited.
    """
    wallet = settings.WALLET
    if not wallet:
        return []

    since = datetime.now(tz=timezone.utc) - timedelta(days=1)
    transfers = await _fetch_incoming(wallet, since)
    if not transfers:
        return []

    credited: list[int] = []
    async with SessionLocal() as session:
        pending = list(
            await session.scalars(
                select(Deposit).where(
                    Deposit.status == "pending",
                    Deposit.method.in_(
                        (deposit_service.METHOD_TON, deposit_service.METHOD_SBP)
                    ),
                )
            )
        )
        if not pending:
            return []

        used_hashes: set[str] = set()
        for dep in pending:
            if dep.tx_hash:
                used_hashes.add(dep.tx_hash)

        for tx in transfers:
            if not tx["hash"] or tx["hash"] in used_hashes:
                continue
            amount = _normalise(tx["amount"])

            # 1) a comment naming the deposit id wins
            target: Deposit | None = None
            dep_id = _comment_deposit_id(tx["comment"])
            if dep_id:
                for dep in pending:
                    if dep.id == dep_id and dep.status == "pending":
                        target = dep
                        break
            # 2) otherwise match on the amount
            if target is None:
                for dep in pending:
                    if dep.status != "pending" or dep.tx_hash:
                        continue
                    want = _normalise(dep.paid_amount if dep.method != deposit_service.METHOD_TON else dep.amount)
                    if abs(amount - want) <= AMOUNT_TOLERANCE:
                        target = dep
                        break

            if target is None:
                continue

            target.tx_hash = tx["hash"]
            target.status = "credited"
            target.credited_at = datetime.now(tz=timezone.utc).replace(tzinfo=None)
            target.admin_note = f"auto-verified tx {tx['hash'][:16]}"
            user = await session.get(User, target.user_id)
            if user is not None:
                from bot.core.db.models import TxType
                from bot.core.services import economy

                await economy.credit(
                    session,
                    user,
                    round(target.amount + (target.bonus or 0.0), 6),
                    TxType.DEPOSIT,
                    note=f"deposit #{target.id} auto-verified",
                )
            credited.append(target.id)
            log.info("Deposit #%s auto-verified from TON tx %s", target.id, tx["hash"][:16])

        if credited:
            await session.commit()

    return credited


async def run_forever() -> None:
    """Poll the wallet and credit matching deposits."""
    log.info("Auto payment check started for wallet %s", settings.WALLET[:12])
    while True:
        try:
            await asyncio.sleep(POLL_SECONDS)
            await check_once()
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover
            log.warning("Auto payment check failed: %s", exc)
