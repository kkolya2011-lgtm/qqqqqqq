"""Provably-fair helpers: server seed, client seed, HMAC-based roll."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from bot.core.db.models import Setting

SERVER_SEED_KEY = "server_seed"
CLIENT_SEED_KEY = "client_seed"


def new_server_seed() -> str:
    return secrets.token_hex(32)


def new_client_seed() -> str:
    return secrets.token_hex(8)


@dataclass
class Fairness:
    server_seed: str
    client_seed: str
    nonce: int

    def roll(self, max_value: int) -> int:
        """HMAC-SHA256(server_seed, client_seed:nonce) -> int in [0, max_value)."""
        msg = f"{self.client_seed}:{self.nonce}".encode()
        digest = hmac.new(self.server_seed.encode(), msg, hashlib.sha256).digest()
        return int.from_bytes(digest, "big") % max_value

    def float_roll(self) -> float:
        """Float in [0, 1) with 8 decimal digits of precision."""
        msg = f"{self.client_seed}:{self.nonce}".encode()
        digest = hmac.new(self.server_seed.encode(), msg, hashlib.sha256).digest()
        return int.from_bytes(digest[:8], "big") / float(2**64)


async def get_server_seed(session: AsyncSession) -> str:
    row = await session.get(Setting, SERVER_SEED_KEY)
    if row is None or not row.value:
        seed = new_server_seed()
        if row is None:
            session.add(Setting(key=SERVER_SEED_KEY, value=seed))
        else:
            row.value = seed
        await session.flush()
        return seed
    return row.value


async def get_client_seed(session: AsyncSession, telegram_id: int) -> str:
    key = f"{CLIENT_SEED_KEY}:{telegram_id}"
    row = await session.get(Setting, key)
    if row is None or not row.value:
        seed = new_client_seed()
        if row is None:
            session.add(Setting(key=key, value=seed))
        else:
            row.value = seed
        await session.flush()
        return seed
    return row.value


async def rotate_server_seed(session: AsyncSession) -> str:
    """Rotate the server seed (admin action). Old seed is revealed to users."""
    row = await session.get(Setting, SERVER_SEED_KEY)
    old = row.value if row else ""
    new = new_server_seed()
    if row is None:
        session.add(Setting(key=SERVER_SEED_KEY, value=new))
    else:
        row.value = new
    await session.flush()
    return old


def verify(server_seed: str, client_seed: str, nonce: int, target: int) -> int:
    """Recompute a roll so the user can verify it themselves."""
    return Fairness(server_seed, client_seed, nonce).roll(target)
