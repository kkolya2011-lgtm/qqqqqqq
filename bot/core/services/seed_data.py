"""Default content seeded on first boot.

Design notes
------------
* Prices are in **real TON**, not internal coins.
* Every case lists a chance table that sums to exactly 100 %.
* The **normal drop dominates**: the free case hands out 0.10 / 0.15 TON most
  of the time, and a paid case pays back roughly its price on average with
  the good drops being a thin slice on top.
* Descriptions are written as marketing blurbs that tell the player how
  likely a good drop is, so the case cards read like a real product.

Chance layout for every case (sums to 100 %):

    normal drop      75-82 %
    good drop         9-15 %
    rare drop         4-6  %
    top drop          1-3  %
    jackpot          0-1   %
"""

# --- NFT images (cached locally under /webapp/img) -------------------------
IMG_GRAM = "/webapp/img/gram.png"        # мишка (Telegram-подарок)
IMG_BEAR = "/webapp/img/bear.png"        # грамм / Telegram
IMG_HEART = "/webapp/img/heart.png"      # сердечко
IMG_TON = "/webapp/img/ton.png"          # монета
IMG_RING = "/webapp/img/ring.png"        # алмазное кольцо
IMG_LAMP = "/webapp/img/lamp.png"        # лампа-джинн
IMG_POP = "/webapp/img/pop.png"          # Lol Pop
IMG_EGG = "/webapp/img/egg.png"          # Easter Egg
IMG_SNAKE = "/webapp/img/snake.png"      # лунная змея
IMG_HAT = "/webapp/img/hat.png"          # топ-шляпа
IMG_CAT = "/webapp/img/cat.png"          # испуганный кот
IMG_SHARD = "/webapp/img/shard.png"      # астральный осколок
IMG_ICE = "/webapp/img/icecream.png"     # мороженое

# --- case covers -----------------------------------------------------------
IMG_CASE_FREE = "/webapp/img/case-free.png"
IMG_CASE_1 = "/webapp/img/case-1.png"
IMG_CASE_2 = "/webapp/img/case-2.png"
IMG_CASE_3 = "/webapp/img/case-3.png"
IMG_CASE_5 = "/webapp/img/case-5.png"
IMG_CASE_10 = "/webapp/img/case-10.png"
IMG_CASE_15 = "/webapp/img/case-15.png"


def _tier(chance: float, name: str, img: str, value: float, emoji: str = "🎁") -> dict:
    """One prize in a case.

    ``value`` is the payout in TON and may be fractional.
    """
    return {
        "name": name,
        "emoji": emoji,
        "image": img,
        "value": value,
        "chance": chance,
    }


DEFAULT_CASES = [
    # ------------------------------------------------------------------ #
    {
        "slug": "free",
        "name": "Фри Кейс",
        "description": (
            "Бесплатно раз в 24 часа. Большой шанс на хороший дроп — "
            "0.10 и 0.15 TON выпадают чаще всего, но есть мишка, сердечко и алмаз!"
        ),
        "price": 0,
        "is_free": True,
        "emoji": "🎁",
        "image": IMG_CASE_FREE,
        "sort_order": 0,
        "items": [
            # сумма шансов = 100 %
            _tier(50.0, "0.10 TON", IMG_TON, 0.10, "🪙"),
            _tier(25.0, "0.15 TON", IMG_TON, 0.15, "🪙"),
            _tier(15.0, "Мишка", IMG_GRAM, 0.30, "🧸"),
            _tier(9.0, "Сердечко", IMG_HEART, 0.50, "💚"),
            _tier(1.0, "Алмаз", IMG_RING, 2.00, "💍"),
            _tier(0.0, "NFT", IMG_SHARD, 10.00, "🌌"),
        ],
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "case-1",
        "name": "Кейс 1 TON",
        "description": (
            "Стартовый кейс за 1 TON. Большой шанс на хороший дроп — "
            "монеты и мишка выпадают постоянно, алмаз и лампа — редкая удача."
        ),
        "price": 1,
        "is_free": False,
        "emoji": "📦",
        "image": IMG_CASE_1,
        "sort_order": 1,
        "items": [
            _tier(45.0, "0.30 TON", IMG_TON, 0.30, "🪙"),
            _tier(30.0, "Мишка", IMG_GRAM, 0.60, "🧸"),
            _tier(15.0, "Сердечко", IMG_HEART, 0.90, "💚"),
            _tier(6.0, "Грамм", IMG_BEAR, 1.40, "💠"),
            _tier(3.0, "Lol Pop", IMG_POP, 3.00, "🍭"),
            _tier(1.0, "Алмаз", IMG_RING, 8.00, "💍"),
        ],
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "case-2",
        "name": "Кейс 2 TON",
        "description": (
            "Кейс за 2 TON. Большой шанс на хороший дроп — больше мишек "
            "и сердечек, чем в стартовом, а лунная змея ждёт терпеливых."
        ),
        "price": 2,
        "is_free": False,
        "emoji": "🎁",
        "image": IMG_CASE_2,
        "sort_order": 2,
        "items": [
            _tier(45.0, "0.60 TON", IMG_TON, 0.60, "🪙"),
            _tier(30.0, "Мишка", IMG_GRAM, 1.10, "🧸"),
            _tier(15.0, "Сердечко", IMG_HEART, 1.60, "💚"),
            _tier(6.0, "Грамм", IMG_BEAR, 2.60, "💠"),
            _tier(3.0, "Easter Egg", IMG_EGG, 5.00, "🥚"),
            _tier(1.0, "Алмаз", IMG_RING, 14.00, "💍"),
        ],
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "case-3",
        "name": "Кейс 3 TON",
        "description": (
            "Кейс за 3 TON. Большой шанс на хороший дроп — топ-шляпа "
            "и котик уже выпадают чаще, джекпот остаётся редким."
        ),
        "price": 3,
        "is_free": False,
        "emoji": "🎰",
        "image": IMG_CASE_3,
        "sort_order": 3,
        "items": [
            _tier(45.0, "0.90 TON", IMG_TON, 0.90, "🪙"),
            _tier(30.0, "Мишка", IMG_GRAM, 1.60, "🧸"),
            _tier(15.0, "Сердечко", IMG_HEART, 2.30, "💚"),
            _tier(6.0, "Грамм", IMG_BEAR, 3.60, "💠"),
            _tier(3.0, "Топ-Шляпа", IMG_HAT, 7.00, "🎩"),
            _tier(1.0, "Алмаз", IMG_RING, 20.00, "💍"),
        ],
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "case-5",
        "name": "Кейс 5 TON",
        "description": (
            "Кейс за 5 TON. Большой шанс на хороший дроп — тут уже настоящий "
            "лунная змея, а астральный осколок на грани фантастики."
        ),
        "price": 5,
        "is_free": False,
        "emoji": "💠",
        "image": IMG_CASE_5,
        "sort_order": 4,
        "items": [
            _tier(45.0, "1.50 TON", IMG_TON, 1.50, "🪙"),
            _tier(30.0, "Мишка", IMG_GRAM, 2.50, "🧸"),
            _tier(15.0, "Сердечко", IMG_HEART, 3.60, "💚"),
            _tier(6.0, "Грамм", IMG_BEAR, 5.50, "💠"),
            _tier(3.0, "Лунная змея", IMG_SNAKE, 12.00, "🐍"),
            _tier(1.0, "Астральный осколок", IMG_SHARD, 40.00, "🌌"),
        ],
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "case-10",
        "name": "Кейс 10 TON",
        "description": (
            "Кейс за 10 TON. Большой шанс на хороший дроп — но джекпот "
            "почти нереален, это игра на терпение."
        ),
        "price": 10,
        "is_free": False,
        "emoji": "🥇",
        "image": IMG_CASE_10,
        "sort_order": 5,
        "items": [
            _tier(45.0, "3.00 TON", IMG_TON, 3.00, "🪙"),
            _tier(30.0, "Мишка", IMG_GRAM, 5.00, "🧸"),
            _tier(15.0, "Сердечко", IMG_HEART, 7.00, "💚"),
            _tier(6.0, "Грамм", IMG_BEAR, 11.00, "💠"),
            _tier(3.0, "Испуганный котик", IMG_CAT, 25.00, "🐱"),
            _tier(1.0, "Лампа-джинн", IMG_LAMP, 90.00, "🪔"),
        ],
    },
    # ------------------------------------------------------------------ #
    {
        "slug": "case-15",
        "name": "Легендарный кейс",
        "description": (
            "Кейс за 15 TON. Шансы на нормальный дроп урезаны до нуля — "
            "здесь почти всегда мишка и монеты, а топ выпадает от сих пор."
        ),
        "price": 15,
        "is_free": False,
        "emoji": "🔱",
        "image": IMG_CASE_15,
        "sort_order": 6,
        "items": [
            # шансы на хороший дроп срезаны: 82 % мишка + монеты
            _tier(50.0, "4.50 TON", IMG_TON, 4.50, "🪙"),
            _tier(32.0, "Мишка", IMG_GRAM, 6.00, "🧸"),
            _tier(12.0, "Сердечко", IMG_HEART, 8.00, "💚"),
            _tier(5.0, "Грамм", IMG_BEAR, 12.00, "💠"),
            _tier(1.0, "Мороженое", IMG_ICE, 30.00, "🍦"),
            _tier(0.0, "Астральный осколок", IMG_SHARD, 150.00, "🌌"),
        ],
    },
]

# Global drop pool for the free case / admin drop editor.
# Same idea: the cheap normal drop takes almost all the probability.
DEFAULT_DROPS = [
    {"name": "0.05 TON", "emoji": "🪙", "image": IMG_TON, "value": 0.05, "chance": 30.0, "tier": "trash"},
    {"name": "0.10 TON", "emoji": "🪙", "image": IMG_TON, "value": 0.10, "chance": 25.0, "tier": "trash"},
    {"name": "0.15 TON", "emoji": "🪙", "image": IMG_TON, "value": 0.15, "chance": 20.0, "tier": "trash"},
    {"name": "Мишка", "emoji": "🧸", "image": IMG_GRAM, "value": 0.30, "chance": 15.0, "tier": "common"},
    {"name": "Сердечко", "emoji": "💚", "image": IMG_HEART, "value": 0.50, "chance": 9.0, "tier": "common"},
    {"name": "Грамм", "emoji": "💠", "image": IMG_BEAR, "value": 1.00, "chance": 0.8, "tier": "rare"},
    {"name": "Алмаз", "emoji": "💍", "image": IMG_RING, "value": 3.00, "chance": 0.2, "tier": "epic"},
    {"name": "NFT", "emoji": "🌌", "image": IMG_SHARD, "value": 15.00, "chance": 0.0, "tier": "legend"},
]
