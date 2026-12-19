"""Минное поле (mines) — pick tiles, each safe tile raises the multiplier."""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import TxType, User
from bot.core.games.base import GameState, house_multiplier, save_round, settle
from bot.core.services import economy

GAME = "mines"

MINES_COUNT = 3
TILES = 25
# fair multiplier curve for a 3-mine / 25-tile field
FAIR_MULTIPLIERS = {
    0: 1.62,   # after 1 safe tile
    1: 2.35,
    2: 3.55,
    3: 5.45,
    4: 8.6,
    5: 13.9,
    6: 23.0,
    7: 39.5,
    8: 70.0,
    9: 129.0,
    10: 248.0,
    11: 497.0,
    12: 1060.0,
    13: 2450.0,
    14: 6200.0,
    15: 17000.0,
    16: 52000.0,
    17: 190000.0,
    18: 900000.0,
    19: 6000000.0,
    20: 60000000.0,
    21: 600000000.0,
}


def make_field(mines: int = MINES_COUNT, tiles: int = TILES) -> list[int]:
    """Pick `mines` random tile indexes out of `tiles`."""
    import random

    return sorted(random.SystemRandom().sample(range(tiles), mines))


def multiplier_for(opened: int, mines: int = MINES_COUNT) -> float:
    """Multiplier after opening `opened` safe tiles."""
    fair = FAIR_MULTIPLIERS.get(opened)
    if fair is None:
        # extrapolate the tail geometrically
        fair = FAIR_MULTIPLIERS[21] * (5.0 ** (opened - 21))
    # scale for a different mine count
    if mines != MINES_COUNT:
        fair = fair ** ((MINES_COUNT * (TILES - 1)) / (mines * (TILES - 1)))
    return house_multiplier(fair)


async def start(session: AsyncSession, user: User, bet: float, mines: int = MINES_COUNT) -> dict:
    mines = max(1, min(int(mines), 10))
    await economy.debit(session, user, bet, TxType.BET, note=f"game mines ({mines})")
    field = make_field(mines)
    state = GameState(
        {
            "bet": bet,
            "mines": mines,
            "field": field,       # server only — never sent to the client
            "opened": [],
            "phase": "playing",
        }
    )
    await save_round(session, user, GAME, bet, state)
    return {
        "game": GAME,
        "bet": bet,
        "mines": mines,
        "tiles": TILES,
        "opened": [],
        "phase": "playing",
        "next_multiplier": multiplier_for(1, mines),
    }


async def open_tile(
    session: AsyncSession, user: User, round_id: int, tile: int
) -> dict:
    from bot.core.games.base import load_round

    row = await load_round(session, user, GAME)
    if row is None:
        raise ValueError("no active mines round")

    state = GameState.from_json(row.state)
    bet = float(state.data.get("bet", row.bet))
    mines = int(state.data.get("mines", MINES_COUNT))
    field = list(state.data.get("field", []))
    opened = list(state.data.get("opened", []))

    tile = int(tile)
    if tile < 0 or tile >= TILES:
        return {"error": "invalid tile"}
    if tile in opened:
        return {"error": "tile already opened"}

    is_mine = tile in field
    if is_mine:
        await economy.debit(session, user, 0, TxType.BET, note="mines bust")
        net = -bet
        user.total_wagered = (user.total_wagered or 0) + bet
        user.games_played = (user.games_played or 0) + 1
        state.data.update({"phase": "busted", "opened": opened + [tile]})
        await save_round(session, user, GAME, bet, state, status="finished", profit=net, round_id=row.id)
        return {
            "game": GAME,
            "hit_mine": True,
            "tile": tile,
            "opened": opened,
            "mines": field,
            "payout": 0,
            "profit": net,
            "balance": user.balance,
        }

    opened.append(tile)
    multiplier = multiplier_for(len(opened), mines)
    payout, net = await settle(session, user, bet, multiplier, GAME, f"mines x{len(opened)}")

    safe_tiles = TILES - mines
    all_safe_opened = len(opened) >= safe_tiles
    state.data.update(
        {
            "opened": opened,
            "phase": "won" if all_safe_opened else "playing",
        }
    )
    await save_round(session, user, GAME, bet, state, status="finished" if all_safe_opened else "active", profit=net, round_id=row.id)

    return {
        "game": GAME,
        "hit_mine": False,
        "tile": tile,
        "opened": opened,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "won_all": all_safe_opened,
        "balance": user.balance,
        "next_multiplier": multiplier_for(len(opened) + 1, mines),
    }


async def cashout(
    session: AsyncSession, user: User, round_id: int
) -> dict:
    """Cash out of a mines round at the current multiplier."""
    from bot.core.games.base import load_round

    row = await load_round(session, user, GAME)
    if row is None:
        raise ValueError("no active mines round")

    state = GameState.from_json(row.state)
    bet = float(state.data.get("bet", row.bet))
    mines = int(state.data.get("mines", MINES_COUNT))
    opened = list(state.data.get("opened", []))
    if not opened:
        return {"error": "open at least one tile first"}

    multiplier = multiplier_for(len(opened), mines)
    payout, net = await settle(session, user, bet, multiplier, GAME, f"mines cashout x{len(opened)}")
    state.data.update({"phase": "cashed"})
    await save_round(session, user, GAME, bet, state, status="finished", profit=net, round_id=row.id)

    return {
        "game": GAME,
        "cashed": True,
        "multiplier": multiplier,
        "payout": payout,
        "profit": net,
        "opened": opened,
        "balance": user.balance,
    }
