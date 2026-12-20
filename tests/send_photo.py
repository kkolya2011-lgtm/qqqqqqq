"""Send a photo from the bot to a user, so it can be forwarded.

BotFather only accepts a real photo, and the browser/clipboard route needs
a user confirmation that is not available in an unattended session.  The bot
sends the picture to the chat instead; from there it is copied and pasted.

Run:  python -m tests.send_photo <user_id> <image-path>
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aiogram import Bot  # noqa: E402
from aiogram.types import FSInputFile  # noqa: E402

from bot.core.config import settings  # noqa: E402


async def main() -> None:
    if len(sys.argv) < 3:
        print("usage: python -m tests.send_photo <user_id> <image>", file=sys.stderr)
        sys.exit(2)

    user_id = int(sys.argv[1])
    image = Path(sys.argv[2]).resolve()
    if not image.exists():
        print(f"no such file: {image}", file=sys.stderr)
        sys.exit(2)

    token = os.environ.get("BOT_TOKEN") or settings.BOT_TOKEN
    async with Bot(token=token) as bot:
        sent = await bot.send_photo(
            user_id,
            photo=FSInputFile(image),
            caption="banner",
        )
        print(f"sent: {sent.message_id}")


if __name__ == "__main__":
    asyncio.run(main())
