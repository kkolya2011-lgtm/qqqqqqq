"""Registry of all available games."""
from __future__ import annotations

from bot.core.games import (
    crane,
    darts,
    mines,
    plinko,
    rocket,
    roulette,
    rps,
    shells,
    upgrader,
    wheel,
)

GAMES = {
    shells.GAME: {
        "module": shells,
        "name": "Наперстки",
        "emoji": "🥛",
        "description": "Угадай, под каким наперстком шарик. Шанс 2 из 3.",
    },
    crane.GAME: {
        "module": crane,
        "name": "Кран",
        "emoji": "🦾",
        "description": "Останови кран точно на призе — получишь максимум.",
    },
    roulette.GAME: {
        "module": roulette,
        "name": "Рулетка",
        "emoji": "🎡",
        "description": "Ставь на число, цвет, чётность или половину стола.",
    },
    rocket.GAME: {
        "module": rocket,
        "name": "Ракетка",
        "emoji": "🚀",
        "description": "Забери выигрыш, пока ракета не взорвалась.",
    },
    mines.GAME: {
        "module": mines,
        "name": "Минное поле",
        "emoji": "💣",
        "description": "Открывай плитки и не наступи на мину.",
    },
    upgrader.GAME: {
        "module": upgrader,
        "name": "Апгрейдер",
        "emoji": "⬆️",
        "description": "Выбери множитель и рискни всем.",
    },
    plinko.GAME: {
        "module": plinko,
        "name": "Плинк",
        "emoji": "🎯",
        "description": "Шарик падает по гвоздям — чем ниже ячейка, тем больше выигрыш.",
    },
    darts.GAME: {
        "module": darts,
        "name": "Дартс",
        "emoji": "🎯",
        "description": "Бросай в мишень: чем ближе к бублику, тем крупнее выплата.",
    },
    wheel.GAME: {
        "module": wheel,
        "name": "Колесо",
        "emoji": "🎡",
        "description": "Крути колесо — сектор решает, сколько заберёшь.",
    },
    rps.GAME: {
        "module": rps,
        "name": "Камень-Ножницы-Бумага",
        "emoji": "✊",
        "description": "Дуэль с ботом: победа — x2, ничья — возврат ставки.",
    },
}

GAME_IDS = list(GAMES.keys())


def get_game(game_id: str):
    entry = GAMES.get(game_id)
    return entry["module"] if entry else None
