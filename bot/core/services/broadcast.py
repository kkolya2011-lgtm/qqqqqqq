"""Mass mailing to every player of the bot.

Flow
----
1. The admin sends ``/broadcast <text>`` — the text may contain spaces.
2. The bot answers with a preview (how many players will be written to and
   the first 200 characters of the text) and asks for a confirmation.
3. After the admin presses the "Отправить" button the message goes out to
   every player with a small pause between the messages, so Telegram's
   flood limits (30 messages per second) are never hit.

Players who blocked the bot cannot be reached, so their messages are
counted as "skipped" instead of breaking the mailing.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import Broadcast, User

log = logging.getLogger(__name__)

# Telegram allows ~30 messages per second per bot.  A small pause between
# the messages keeps the mailing below that limit even for big audiences.
DEFAULT_DELAY = 0.07

# Telegram refuses messages longer than 4096 characters.
MAX_TEXT_LENGTH = 4096

# How much of the text is shown in the preview.
PREVIEW_LENGTH = 200


class BroadcastError(Exception):
    """Raised when a broadcast cannot be sent."""


@dataclass
class BroadcastResult:
    """What happened during a mailing."""

    total: int = 0        # players we tried to write to
    sent: int = 0        # messages delivered
    skipped: int = 0     # blocked / unreachable players

    def as_dict(self) -> dict:
        return {"total": self.total, "sent": self.sent, "skipped": self.skipped}


async def recipients(session: AsyncSession) -> list[int]:
    """Telegram ids of every known player."""
    rows = await session.scalars(select(User.telegram_id).order_by(User.id))
    return list(rows.all())


async def recipient_count(session: AsyncSession) -> int:
    """How many players would receive a mailing right now."""
    from sqlalchemy import func

    count = await session.scalar(select(func.count(User.id)))
    return int(count or 0)


def preview(text: str, length: int = PREVIEW_LENGTH) -> str:
    """Shorten the text for the confirmation preview."""
    text = (text or "").strip()
    if len(text) <= length:
        return text
    return text[:length].rstrip() + "…"


async def send_broadcast(
    bot: Bot,
    session: AsyncSession,
    text: str,
    delay: float = DEFAULT_DELAY,
    admin_id: int = 0,
) -> BroadcastResult:
    """Send ``text`` to every player and store the result in the history.

    Blocked players are skipped and counted, so one unhappy player never
    stops the mailing.
    """
    text = (text or "").strip()
    if not text:
        raise BroadcastError("Текст рассылки пуст")
    if len(text) > MAX_TEXT_LENGTH:
        raise BroadcastError(
            f"Текст слишком длинный (максимум {MAX_TEXT_LENGTH} символов)"
        )

    targets = await recipients(session)
    result = BroadcastResult(total=len(targets))

    for tg_id in targets:
        try:
            await bot.send_message(tg_id, text)
            result.sent += 1
        except TelegramForbiddenError:
            # The player blocked the bot — nothing we can do about it.
            result.skipped += 1
        except TelegramBadRequest as exc:
            # Telegram refuses the message (blocked bot, deleted account,
            # invalid text) — skip this player and keep going.
            result.skipped += 1
            log.info("Broadcast skipped for %s: %s", tg_id, exc)
        except Exception as exc:  # pragma: no cover - network hiccups
            result.skipped += 1
            log.warning("Broadcast failed for %s: %s", tg_id, exc)

        if delay > 0:
            await asyncio.sleep(delay)

    row = Broadcast(
        admin_id=admin_id,
        text=text,
        total=result.total,
        sent=result.sent,
        skipped=result.skipped,
        status="sent",
    )
    session.add(row)
    await session.flush()
    return result


async def list_broadcasts(session: AsyncSession, limit: int = 10) -> list[Broadcast]:
    """The most recent mailings, newest first."""
    rows = await session.scalars(
        select(Broadcast).order_by(Broadcast.id.desc()).limit(limit)
    )
    return list(rows.all())
