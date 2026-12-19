"""Generate a valid Telegram initData string for local testing.

The signature is computed exactly the way Telegram does it, so the WebApp can
be exercised end-to-end without a real Telegram client.

Usage:
    python -m tests.make_init_data [telegram_id] [username]
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.core.config import settings  # noqa: E402


def build_init_data(
    token: str, user: dict, auth_date: int | None = None
) -> str:
    auth_date = auth_date or int(time.time())
    pairs = {"auth_date": str(auth_date), "query_id": "AAE-test", "user": json.dumps(user, separators=(",", ":"))}

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    signature = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    return urlencode({**pairs, "hash": signature})


def main() -> None:
    token = os.environ.get("BOT_TOKEN") or settings.BOT_TOKEN
    if not token:
        print("BOT_TOKEN is empty — set it in .env or as an env var", file=sys.stderr)
        sys.exit(1)

    tg_id = int(sys.argv[1]) if len(sys.argv) > 1 else 777000111
    username = sys.argv[2] if len(sys.argv) > 2 else "test_admin"

    user = {
        "id": tg_id,
        "first_name": "Test",
        "last_name": "Admin",
        "username": username,
        "language_code": "ru",
        "is_premium": False,
    }
    print(build_init_data(token, user))


if __name__ == "__main__":
    main()
