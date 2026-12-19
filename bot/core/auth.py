"""Telegram WebApp initData validation (HMAC-SHA256 per Telegram docs)."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from bot.core.config import settings

MAX_AGE_SECONDS = 86400  # 24h


def validate_init_data(init_data: str, max_age: int = MAX_AGE_SECONDS) -> dict | None:
    """Validate the `initData` string. Returns the parsed user dict or None."""
    if not init_data or not settings.BOT_TOKEN:
        return None

    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    except Exception:
        return None

    hash_value = pairs.pop("hash", None)
    if not hash_value:
        return None

    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(pairs.items(), key=lambda kv: kv[0])
    )

    secret_key = hmac.new(
        b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256
    ).digest()
    computed = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed, hash_value):
        return None

    # freshness check
    auth_date = pairs.get("auth_date")
    if auth_date and time.time() - int(auth_date) > max_age:
        return None

    try:
        user = json.loads(pairs.get("user", "{}"))
    except (ValueError, TypeError):
        return None

    user["_raw"] = pairs
    return user


def user_id_from_init_data(init_data: str) -> int | None:
    user = validate_init_data(init_data)
    if not user:
        return None
    tid = user.get("id")
    return int(tid) if tid is not None else None
