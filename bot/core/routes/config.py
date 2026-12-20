"""Public runtime configuration for the WebApp (social links, wallet)."""
from __future__ import annotations

from fastapi import APIRouter

from bot.core.config import settings

router = APIRouter(prefix="/api", tags=["config"])


@router.get("/config")
async def public_config() -> dict:
    """Settings the frontend needs before the user is authenticated."""
    # Without a multi link the frontend falls back to the channel.
    multi = settings.MULTI_LINK_URL or settings.CHANNEL_URL
    return {
        "channel_url": settings.CHANNEL_URL,
        "chat_url": settings.CHAT_URL,
        "multi_link_url": multi,
        "wallet": settings.WALLET,
        "min_bet": settings.MIN_BET,
        "max_bet": settings.MAX_BET,
        "house_edge": settings.HOUSE_EDGE,
        "free_case_cooldown_hours": settings.FREE_CASE_COOLDOWN_HOURS,
    }
