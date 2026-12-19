"""Regenerate webapp/preview.html with a fresh signed initData.

Usage:  python -m tests.build_preview [telegram_id] [username]
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.core.config import settings  # noqa: E402
from tests.make_init_data import build_init_data  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
PREVIEW = BASE / "webapp" / "preview.html"


def main() -> None:
    token = os.environ.get("BOT_TOKEN") or settings.BOT_TOKEN
    if not token:
        print("BOT_TOKEN is empty", file=sys.stderr)
        sys.exit(1)

    tg_id = int(sys.argv[1]) if len(sys.argv) > 1 else settings.admin_ids[0] if settings.admin_ids else 777000111
    username = sys.argv[2] if len(sys.argv) > 2 else "preview_user"

    html = PREVIEW.read_text(encoding="utf-8")
    init_data = build_init_data(
        token, {"id": tg_id, "username": username, "first_name": "Preview"}
    )
    html = html.replace("__INIT_DATA__", init_data)
    PREVIEW.write_text(html, encoding="utf-8")
    print(f"preview.html updated (initData for {username}/{tg_id})")


if __name__ == "__main__":
    main()
