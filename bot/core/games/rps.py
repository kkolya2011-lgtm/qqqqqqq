"""Камень, ножницы, бумага (rps) — a quick duel against the house.

A win pays double, a draw returns the stake and a loss takes it.  The bot
is a pure player: it picks rock, paper or scissors at random, so the
outcome is decided on the server.
"""
from __future__ import annotations

import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "rps"

CHOICES = ("rock", "paper", "scissors")
EMOJIS = {"rock": "✊", "paper": "✋", "scissors": "✂️"}
NAMES = {"rock": "Камень", "paper": "Бумага", "scissors": "Ножницы"}

# What beats what.
BEATS = {"rock": "scissors", "paper": "rock", "scissors": "paper"}


def bot_choice() -> str:
    return CHOICES[secrets.randbelow(3)]


def resolve(player: str, opponent: str) -> str:
    """Return ``win`` / ``lose`` / ``draw``."""
    if player == opponent:
        return "draw"
    if BEATS[player] == opponent:
        return "win"
    return "lose"


async def play(session: AsyncSession, user: User, bet: float, choice: str) -> dict:
    """Play one round of rock-paper-scissors."""
    choice = choice if choice in CHOICES else "rock"
    await economy.debit(session, user, bet, TxType.BET, note="game rps")

    opponent = bot_choice()
    outcome = resolve(choice, opponent)

    raw = 2.0 if outcome == "win" else (1.0 if outcome == "draw" else 0.0)
    won = outcome != "lose"
    multiplier = house_multiplier(raw) if won else 0.0

    payout, net = await settle(session, user, bet, multiplier, GAME, f"rps {outcome}")

    state = GameState(
        {"bet": bet, "choice": choice, "opponent": opponent, "outcome": outcome}
    )
    await save_round(session, user, GAME, bet, state, status="finished", profit=net)

    return {
        "game": GAME,
        "choice": choice,
        "choice_emoji": EMOJIS[choice],
        "opponent": opponent,
        "opponent_emoji": EMOJIS[opponent],
        "outcome": outcome,
        "won": won,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "balance": user.balance,
    }
