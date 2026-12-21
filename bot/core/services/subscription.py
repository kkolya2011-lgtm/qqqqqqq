"""Subscription gate.

Players have to be subscribed to the channel and to the chat before they can
play.  The check uses Telegram's ``getChatMember`` with the player's own
telegram id, so it cannot be faked from the browser.

The check is intentionally forgiving: if Telegram is unreachable the player is
let through rather than locked out of the casino.
"""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot.core.config import settings

log = logging.getLogger(__name__)

# The chat handles that are checked.  Both are plain usernames.
REQUIRED = ("noplayhub", "nosalerchat")


def _handles() -> list[str]:
    """The list of channels/chats to check, taken from the settings."""
    out: list[str] = []
    for url in (settings.CHANNEL_URL, settings.CHAT_URL):
        handle = (url or "").rstrip("/").rsplit("/", 1)[-1]
        if handle.startswith("+") or not handle:
            # Invite links have no username, so they cannot be checked.
            continue
        if handle and handle not in out:
            out.append(handle)
    return out or list(REQUIRED)


async def check_subscription(bot: Bot, telegram_id: int) -> dict:
    """Return ``{subscribed, missing, error}`` for the given player.

    ``missing`` lists the handles the player still has to join.  A failure to
    reach Telegram is reported through ``error`` and does not block the player.
    """
    handles = _handles()
    missing: list[str] = []
    error = False

    for handle in handles:
        try:
            member = await bot.get_chat_member(handle, telegram_id)
        except TelegramAPIError as exc:
            log.warning("subscription check failed for %s: %s", handle, exc)
            error = True
            continue
        status = member.status
        # "left" and "kicked" mean the player is not in the chat any more.
        if status in ("left", "kicked"):
            missing.append(handle)

    return {
        "subscribed": not missing,
        "missing": missing,
        "error": error,
        "required": handles,
    }
