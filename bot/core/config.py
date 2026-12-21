"""Central configuration. All values come from environment / .env file."""
from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Telegram ---
    BOT_TOKEN: str = ""
    BOT_USERNAME: str = "noplayhub_bot"
    ADMIN_IDS: str = ""            # comma separated telegram user ids
    WEBAPP_URL: str = ""           # public https url of the web app
    APP_SHORT_NAME: str = "nosaler"

    # --- TON ---
    WALLET: str = "UQAUhd7_xqX1M8ybng3_6NEUH79tAZpHOa8Y6Agkzn9Z74U2"
    TON_API_KEY: str = ""
    START_BALANCE: float = 0.0

    # --- Social links (shown in the web app) ---
    CHANNEL_URL: str = "https://t.me/noplayhub"
    CHAT_URL: str = "https://t.me/nosalerchat"
    # One link that opens both the channel and the chat at once.
    # Telegram invites look like https://t.me/+AbCdEf — create one in the
    # channel ("Пригласительные ссылки") and paste it here.
    MULTI_LINK_URL: str = ""

    # --- Database ---
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'data' / 'casino.db'}"

    # --- Server ---
    HOST: str = "0.0.0.0"
    PORT: int = 8080
    WEBAPP_BASE: str = "/webapp"
    # How often the app pings its own health endpoint (keeps the container
    # awake on hosts that sleep idle services).  0 disables it.
    KEEPALIVE_SECONDS: int = 240

    # --- Economy (real TON) ---
    # New players start with nothing — they have to top the balance up.
    START_BALANCE_COINS: float = 0.0
    DAILY_BONUS_AMOUNT: float = 1.0
    FREE_CASE_COOLDOWN_HOURS: int = 24

    # --- House edge / RTP ---
    HOUSE_EDGE: float = 0.04        # 4% house edge on games
    MIN_BET: float = 0.05
    MAX_BET: float = 100.0

    # --- Referral ---
    REFERRAL_REWARD: float = 0.1    # 10% of the referred player's deposit

    # --- Deposits (top-up) ---
    # How many TON one unit of each currency is worth.
    STAR_RATE: float = 0.02        # 1 Telegram Star  -> 0.02 TON
    # СБП is paid in roubles; 1 TON is worth this many roubles.
    SBP_RUB_PER_TON: float = 120.0
    SBP_BONUS_PERCENT: float = 0.0  # extra % credited on top for СБП
    STARS_BONUS_PERCENT: float = 0.0
    MIN_DEPOSIT: float = 1.0        # minimum TON per top-up
    MAX_DEPOSIT: float = 1000.0     # maximum TON per top-up
    DEPOSIT_BONUS: float = 0.0      # default bonus % for every method
    # The smallest top-up, given in the currency the player actually pays in.
    # 50 roubles, 50 stars and 0.5 TON.
    MIN_DEPOSIT_RUB: float = 50.0
    MIN_DEPOSIT_STARS: float = 50.0
    MIN_DEPOSIT_TON: float = 0.5
    # Card / QR details shown to the player for СБП.
    SBP_HOLDER: str = ""
    SBP_BANK: str = ""
    SBP_PHONE: str = ""

    @property
    def admin_ids(self) -> list[int]:
        out: list[int] = []
        for chunk in self.ADMIN_IDS.replace(" ", "").split(","):
            if not chunk:
                continue
            try:
                out.append(int(chunk))
            except ValueError:
                continue
        return out

    def is_admin(self, telegram_id: int) -> bool:
        return telegram_id in self.admin_ids


settings = Settings()

# Make sure the data dir exists for sqlite
if settings.DATABASE_URL.startswith("sqlite"):
    db_path = settings.DATABASE_URL.split("///")[-1]
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("PYTHONUNBUFFERED", "1")
