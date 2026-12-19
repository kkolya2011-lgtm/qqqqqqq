"""Send a one-off test message to every admin so the deployment can be
verified from inside Telegram.

Usage:  python -m tests.notify_admin "текст сообщения"
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aiogram import Bot  # noqa: E402
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo  # noqa: E402

from bot.core.config import settings  # noqa: E402


async def main() -> None:
    text = sys.argv[1] if len(sys.argv) > 1 else "✅ Тест: бот на связи."

    async with Bot(token=settings.BOT_TOKEN) as bot:
        me = await bot.get_me()
        print(f"bot: @{me.username} ({me.first_name})")

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🎮 Открыть казино",
                        web_app=WebAppInfo(
                            url=f"{settings.WEBAPP_URL.rstrip('/')}/webapp/index.html"
                        ),
                    )
                ]
            ]
        )

        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(
                    admin_id,
                    f"🎰 <b>{text}</b>\n\n"
                    f"WebApp: <code>{settings.WEBAPP_URL.rstrip('/')}/webapp/index.html</code>",
                    reply_markup=kb,
                    parse_mode="HTML",
                )
                print(f"sent to {admin_id}: OK")
            except Exception as exc:
                print(f"sent to {admin_id}: FAILED {exc}")


if __name__ == "__main__":
    asyncio.run(main())
