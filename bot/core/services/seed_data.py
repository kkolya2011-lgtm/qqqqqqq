"""Default content seeded on first boot.

Design notes
------------
* Every paid case has an item chance in the 7-10 % band for the *top* tier,
  but the real distribution is heavily skewed: the **normal drop** (the common
  NFT) takes the overwhelming majority of the probability mass and the rare
  items are tiny slivers.  This keeps the RTP low and the grind real.
* The first case is free and can be opened once every 24 hours.  It rolls from
  the global "говнодроп" pool.
* Images are the NFT gift images already used by the project.

Chance layout for every case (sums to 100 %):

    normal drop      82 %
    good drop         9 %   (7-9 % band)
    rare drop         6 %
    top drop          2 %
    jackpot           1 %
"""

# --- shared NFT images (cached locally under /webapp/img) ------------------
IMG_TON = "/webapp/img/ton.png"
IMG_HEART = "/webapp/img/heart.png"
IMG_BEAR = "/webapp/img/bear.png"
IMG_RING = "/webapp/img/ring.png"
IMG_LAMP = "/webapp/img/lamp.png"
IMG_POP = "/webapp/img/pop.png"
IMG_EGG = "/webapp/img/egg.png"
IMG_SNAKE = "/webapp/img/snake.png"
IMG_HAT = "/webapp/img/hat.png"
IMG_CAT = "/webapp/img/cat.png"
IMG_SHARD = "/webapp/img/shard.png"

# --- case cover images -----------------------------------------------------
IMG_CASE_FREE = "/webapp/img/case-free.png"
IMG_CASE_1 = "/webapp/img/case-1.png"
IMG_CASE_10 = "/webapp/img/case-10.png"

IMG_GAME_MINES = "/webapp/img/game-mines.png"
IMG_GAME_ROCKET = "/webapp/img/game-rocket.png"
IMG_GAME_UPGRADER = "/webapp/img/game-upgrader.png"
IMG_GAME_CRANE = "/webapp/img/game-crane.png"
IMG_GAME_SHELLS = "/webapp/img/game-shells.png"
IMG_GAME_ROULETTE = "/webapp/img/game-roulette.png"


def _tier(chance: float, name: str, img: str, value: int, emoji: str = "🎁") -> dict:
    return {
        "name": name,
        "emoji": emoji,
        "image": img,
        "value": value,
        "chance": chance,
    }


DEFAULT_CASES = [
    {
        "slug": "free",
        "name": "Фри Кейс",
        "description": "Бесплатный кейс раз в 24 часа. Внутри — пул говнодропов.",
        "price": 0,
        "is_free": True,
        "emoji": "🎁",
        "image": IMG_CASE_FREE,
        "sort_order": 0,
        "items": [
            _tier(70.0, "Пыль", IMG_TON, 5, "💨"),
            _tier(20.0, "Говнодроп", IMG_TON, 20, "🗑"),
            _tier(6.0, "Мишка", IMG_BEAR, 60, "🧸"),
            _tier(3.0, "Сердечко", IMG_HEART, 120, "💚"),
            _tier(0.7, "Алмазное кольцо", IMG_RING, 500, "💍"),
            _tier(0.3, "Астральный осколок", IMG_SHARD, 1200, "🌌"),
        ],
    },
    {
        "slug": "case1",
        "name": "Кейс 1 TON",
        "description": "Дешёвый кейс. 82 % — обычный дроп, джекпот почти нереален.",
        "price": 100,
        "is_free": False,
        "emoji": "📦",
        "image": IMG_CASE_1,
        "sort_order": 1,
        "items": [
            _tier(82.0, "0.01 TON", IMG_TON, 10, "🪙"),
            _tier(9.0, "Сердечко", IMG_HEART, 45, "💚"),
            _tier(5.0, "Мишка", IMG_BEAR, 120, "🧸"),
            _tier(2.5, "Lol Pop", IMG_POP, 400, "🍭"),
            _tier(1.0, "Рождественское яйцо", IMG_EGG, 1500, "🥚"),
            _tier(0.5, "Лунная змея", IMG_SNAKE, 6000, "🐍"),
        ],
    },
    {
        "slug": "case10",
        "name": "Кейс 10 TON",
        "description": "Основной кейс. Обычный дроп доминирует, топ-призы почти недоступны.",
        "price": 1000,
        "is_free": False,
        "emoji": "🎰",
        "image": IMG_CASE_10,
        "sort_order": 2,
        "items": [
            _tier(82.0, "0.05 TON", IMG_TON, 50, "🪙"),
            _tier(9.0, "Мишка", IMG_BEAR, 400, "🧸"),
            _tier(5.0, "Топ-Шляпа", IMG_HAT, 1500, "🎩"),
            _tier(2.5, "Easter Egg", IMG_EGG, 5000, "🥚"),
            _tier(1.0, "Алмазное кольцо", IMG_RING, 20000, "💍"),
            _tier(0.5, "Гений-лампа", IMG_LAMP, 60000, "🪔"),
        ],
    },
    {
        "slug": "legend",
        "name": "Легендарный кейс",
        "description": "Для хардкор-игроков. 82 % — пустой дроп, джекпот 0.2 %.",
        "price": 10000,
        "is_free": False,
        "emoji": "🔱",
        "image": IMG_CASE_10,
        "sort_order": 3,
        "items": [
            _tier(82.0, "0.25 TON", IMG_TON, 250, "🪙"),
            _tier(9.0, "Топ-Шляпа", IMG_HAT, 2500, "🎩"),
            _tier(5.0, "Испуганный кот", IMG_CAT, 4900, "🐱"),
            _tier(2.5, "Лунная змея", IMG_SNAKE, 30000, "🐍"),
            _tier(1.0, "Гений-лампа", IMG_LAMP, 90000, "🪔"),
            _tier(0.5, "Астральный осколок", IMG_SHARD, 250000, "🌌"),
        ],
    },
]

# Global drop pool for the free case / admin drop editor.
# Same idea: the normal drop takes almost all the probability.
DEFAULT_DROPS = [
    {"name": "Пыль", "emoji": "💨", "image": IMG_TON, "value": 2, "chance": 70.0, "tier": "trash"},
    {"name": "Говнодроп", "emoji": "🗑", "image": IMG_TON, "value": 10, "chance": 20.0, "tier": "trash"},
    {"name": "Мишка", "emoji": "🧸", "image": IMG_BEAR, "value": 50, "chance": 6.0, "tier": "common"},
    {"name": "Сердечко", "emoji": "💚", "image": IMG_HEART, "value": 110, "chance": 2.5, "tier": "common"},
    {"name": "Lol Pop", "emoji": "🍭", "image": IMG_POP, "value": 400, "chance": 0.9, "tier": "rare"},
    {"name": "Easter Egg", "emoji": "🥚", "image": IMG_EGG, "value": 1500, "chance": 0.4, "tier": "epic"},
    {"name": "Алмазное кольцо", "emoji": "💍", "image": IMG_RING, "value": 6000, "chance": 0.15, "tier": "legend"},
    {"name": "Астральный осколок", "emoji": "🌌", "image": IMG_SHARD, "value": 20000, "chance": 0.05, "tier": "legend"},
]
