"""Registry of all available games."""
from __future__ import annotations

from bot.core.games import crane, mines, rocket, roulette, shells, upgrader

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
}

GAME_IDS = list(GAMES.keys())


def get_game(game_id: str):
    entry = GAMES.get(game_id)
    return entry["module"] if entry else None
