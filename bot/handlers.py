"""Telegram bot handlers: menu, balance, cases, games, referral, admin."""
from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BotCommand,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    SuccessfulPayment,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.core.config import settings
from bot.core.db.models import User
from bot.core.db.session import SessionLocal
from bot.core.games import GAMES
from bot.core.services import admin as admin_service
from bot.core.services import broadcast as broadcast_service
from bot.core.services import cases as case_service
from bot.core.services import deposits as deposit_service
from bot.core.services import economy
from bot.core.services import promo as promo_service
from bot.core.services import referral as referral_service

log = logging.getLogger(__name__)
router = Router()

_bot_ref: Bot | None = None

# Pending mailings, keyed by the admin's telegram id.  The text is kept in
# memory between the preview and the confirmation, so a wrong message never
# reaches the players.
_pending_broadcasts: dict[int, str] = {}

# Callback data prefixes of the confirmation buttons.
_BROADCAST_SEND = "broadcast:send"
_BROADCAST_CANCEL = "broadcast:cancel"


def set_bot(bot: Bot) -> None:
    global _bot_ref
    _bot_ref = bot


def _bot_username() -> str:
    return settings.BOT_USERNAME or "casino_bot"


def _webapp_kb(label: str = "🎮 Открыть казино") -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(
        text=label,
        web_app=WebAppInfo(url=f"{settings.WEBAPP_URL.rstrip('/')}/webapp/index.html"),
    )
    kb.adjust(1)
    return kb.as_markup()


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject) -> None:
    """Handle /start, including the referral deep link.

    The filter must NOT be built with ``deep_link=True`` — that variant
    rejects a plain ``/start`` ("Deep-link was missing"), so the bot would
    stay silent on the most common command.
    """
    payload = (command.args or "").strip()
    ref_code = None
    if payload.startswith("ref_"):
        ref_code = payload[4:].strip().upper()

    async with SessionLocal() as session:
        user = await economy.get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username,
            message.from_user.first_name,
        )
        if user.is_banned:
            await message.answer(
                f"🚫 Вы заблокированы в казино.\nПричина: {user.ban_reason or 'не указана'}"
            )
            return

        if ref_code:
            res = await referral_service.apply_referral(session, user, ref_code)
            if res.get("ok"):
                await message.answer(
                    "🎁 <b>Вы присоединились по реферальной ссылке!</b>\n"
                    "Бонус уже начислен на ваш баланс.",
                    parse_mode="HTML",
                )
            elif res.get("error") not in ("Реферальный код уже использован",):
                await message.answer(f"⚠️ {res.get('error')}", parse_mode="HTML")

        # The welcome banner is a real photo, so the message goes out as a
        # picture with the text as its caption.
        caption = (
            "🎰 <b>Добро пожаловать в NoSaler Casino!</b>\n\n"
            f"💰 Баланс: <b>{fmt_ton(user.balance)}</b> TON\n"
            f"🎁 Бесплатный кейс — раз в {settings.FREE_CASE_COOLDOWN_HOURS} ч.\n"
            f"👥 Твой реферальный код: <code>{user.referral_code}</code>\n\n"
            "Открывай кейсы, играй в 6 игр и выводи TON."
        )
        banner = f"{settings.WEBAPP_URL.rstrip('/')}/webapp/img/welcome.jpg"
        try:
            await message.answer_photo(
                banner,
                caption=caption,
                reply_markup=_webapp_kb(),
                parse_mode="HTML",
            )
        except Exception as exc:
            log.warning("Could not send the welcome banner (%s), sending text", exc)
            await message.answer(
                caption,
                reply_markup=_webapp_kb(),
                parse_mode="HTML",
            )


def fmt_ton(value: float | int) -> str:
    from bot.core.formatting import fmt_ton as _fmt

    return _fmt(value)


@router.message(Command("balance", "баланс"))
async def cmd_balance(message: Message) -> None:
    async with SessionLocal() as session:
        user = await economy.get_or_create_user(
            session, message.from_user.id, message.from_user.username
        )
        await message.answer(
            f"💰 Ваш баланс: <b>{fmt_ton(user.balance)}</b> TON\n"
            f"🏆 Всего выиграно: {fmt_ton(user.total_won)}\n"
            f"🎲 Игр сыграно: {user.games_played}\n"
            f"🎁 Кейсов открыто: {user.cases_opened}",
            parse_mode="HTML",
        )


@router.message(Command("cases", "кейсы"))
async def cmd_cases(message: Message) -> None:
    async with SessionLocal() as session:
        all_cases = await case_service.list_cases(session)
        lines = ["🎁 <b>Кейсы:</b>", ""]
        for c in all_cases:
            price = "БЕСПЛАТНО" if c.is_free else f"{fmt_ton(c.price)} TON"
            lines.append(f"{c.emoji} <b>{c.name}</b> — {price}")
        await message.answer(
            "\n".join(lines),
            reply_markup=_webapp_kb("🎁 Открыть кейсы"),
            parse_mode="HTML",
        )


@router.message(Command("games", "игры"))
async def cmd_games(message: Message) -> None:
    lines = ["🎮 <b>Игры:</b>", ""]
    for gid, meta in GAMES.items():
        lines.append(f"{meta['emoji']} <b>{meta['name']}</b> — {meta['description']}")
    await message.answer(
        "\n".join(lines),
        reply_markup=_webapp_kb(),
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


@router.message(Command("help", "помощь"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "🎰 <b>Команды бота:</b>\n\n"
        "/start — открыть казино\n"
        "/balance — текущий баланс\n"
        "/cases — список кейсов\n"
        "/games — список игр\n"
        "/referral — твоя реферальная ссылка\n"
        "/promo КОД — активировать промокод\n"
        "/help — эта справка",
        parse_mode="HTML",
    )


@router.message(Command("referral", "реф"))
async def cmd_referral(message: Message) -> None:
    async with SessionLocal() as session:
        user = await economy.get_or_create_user(
            session, message.from_user.id, message.from_user.username
        )
        link = f"https://t.me/{_bot_username()}?start=ref_{user.referral_code}"
        stats = await referral_service.referral_stats(session, user)
        await message.answer(
            "👥 <b>Реферальная ссылка:</b>\n\n"
            f"{link}\n\n"
            f"Приглашено: {stats['invited']}\n"
            "Пригласи друзей — получи 10% от их депозитов.",
            parse_mode="HTML",
            disable_web_page_preview=True,
        )


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return

    async with SessionLocal() as session:
        stats = await admin_service.dashboard(session)
        u = stats["users"]
        m = stats["money"]
        a = stats["activity"]
        await message.answer(
            "🛠 <b>Админ-панель</b>\n\n"
            f"👥 Пользователей: {u['total']} (+{u['new_24h']} за 24ч)\n"
            f"🚫 Забанено: {u['banned']}\n"
            f"💰 Общий баланс: {fmt_ton(m['total_balance'])} TON\n"
            f"🎲 Поставлено: {fmt_ton(m['total_wagered'])} TON\n"
            f"🏆 Выиграно игроками: {fmt_ton(m['total_won'])} TON\n"
            f"📈 Прибыль казино: {fmt_ton(m['house_profit'])} TON\n"
            f"📦 Открыто кейсов: {a['cases_opened']}\n"
            f"⏳ Заявок на вывод: {a['pending_withdrawals']}\n\n"
            "Полная панель — в веб-приложении (вкладка «Админ»).",
            reply_markup=_webapp_kb("🛠 Открыть админку"),
            parse_mode="HTML",
        )


@router.message(Command("give"))
async def cmd_give(message: Message) -> None:
    """ /give <telegram_id> <amount> — credit a user's balance. """
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return
    parts = (message.text or "").split()
    if len(parts) < 3:
        await message.answer("Формат: <code>/give 123456 500</code>")
        return
    try:
        tid = int(parts[1])
        amount = int(parts[2])
    except ValueError:
        await message.answer("❌ Неверные аргументы")
        return

    from sqlalchemy import select

    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.telegram_id == tid))
        if user is None:
            await message.answer("❌ Пользователь не найден")
            return
        await admin_service.change_balance(session, user, amount, "admin /give")
        await message.answer(
            f"✅ Начислено {amount} TON. Баланс: {fmt_ton(user.balance)}"
        )


@router.message(Command("ban"))
async def cmd_ban(message: Message) -> None:
    """ /ban <telegram_id> [reason] """
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Формат: <code>/ban 123456 причина</code>")
        return
    try:
        tid = int(parts[1])
    except ValueError:
        await message.answer("❌ Неверный ID")
        return
    reason = parts[2] if len(parts) > 2 else "Нарушение правил"

    from sqlalchemy import select

    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.telegram_id == tid))
        if user is None:
            await message.answer("❌ Пользователь не найден")
            return
        await admin_service.set_ban(session, user, True, reason)
        await message.answer(f"🚫 Забанен: {tid}")


def _preview_text(text: str, length: int = 200) -> str:
    """Escape the mailing text so the HTML preview cannot break."""
    import html

    return html.escape(broadcast_service.preview(text, length))


@router.message(Command("broadcast", "рассылка"))
async def cmd_broadcast(message: Message) -> None:
    """ /broadcast <текст> — send a message to every player.

    The text may contain spaces.  Nothing is sent right away: the admin
    first sees a preview with the number of recipients and has to confirm.
    """
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            "Формат: <code>/broadcast Текст сообщения для всех игроков</code>"
        )
        return

    text = parts[1].strip()
    if len(text) > broadcast_service.MAX_TEXT_LENGTH:
        await message.answer(
            "❌ Текст слишком длинный "
            f"(максимум {broadcast_service.MAX_TEXT_LENGTH} символов)"
        )
        return

    async with SessionLocal() as session:
        count = await broadcast_service.recipient_count(session)

    _pending_broadcasts[message.from_user.id] = text

    kb = InlineKeyboardBuilder()
    kb.button(text="📤 Отправить", callback_data=_BROADCAST_SEND)
    kb.button(text="✖️ Отмена", callback_data=_BROADCAST_CANCEL)
    kb.adjust(1)

    await message.answer(
        "📢 <b>Превью рассылки</b>\n\n"
        f"👥 Получателей: <b>{count}</b>\n"
        f"🔤 Длина текста: {len(text)} символов\n\n"
        "<b>Текст:</b>\n"
        f"{_preview_text(text)}",
        reply_markup=kb.as_markup(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == _BROADCAST_SEND)
async def on_broadcast_send(callback: CallbackQuery) -> None:
    """The admin pressed "Отправить" — deliver the message to everyone."""
    if not settings.is_admin(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    text = _pending_broadcasts.pop(callback.from_user.id, None)
    if not text:
        await callback.answer("Рассылка не найдена или уже отправлена", show_alert=True)
        return

    if _bot_ref is None:
        await callback.answer("Бот недоступен", show_alert=True)
        _pending_broadcasts[callback.from_user.id] = text
        return

    await callback.answer("Рассылка запущена…")
    await callback.message.answer("⏳ Рассылка началась, это займёт некоторое время…")

    try:
        async with SessionLocal() as session:
            result = await broadcast_service.send_broadcast(
                _bot_ref, session, text, admin_id=callback.from_user.id
            )
            await session.commit()
    except Exception as exc:  # pragma: no cover - network / telegram failure
        log.exception("Broadcast failed")
        await callback.message.answer(f"❌ Рассылка не удалась: {exc}")
        return

    await callback.message.answer(
        "✅ <b>Рассылка завершена</b>\n\n"
        f"👥 Всего получателей: {result.total}\n"
        f"📤 Доставлено: {result.sent}\n"
        f"🚫 Пропущено (заблокировали бота): {result.skipped}",
        parse_mode="HTML",
    )


@router.callback_query(F.data == _BROADCAST_CANCEL)
async def on_broadcast_cancel(callback: CallbackQuery) -> None:
    """The admin pressed "Отмена" — drop the pending mailing."""
    if not settings.is_admin(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    _pending_broadcasts.pop(callback.from_user.id, None)
    await callback.answer("Рассылка отменена")
    await callback.message.answer("🚫 Рассылка отменена.")


@router.message(Command("broadcasts", "рассылки"))
async def cmd_broadcasts(message: Message) -> None:
    """ /broadcasts — history of the last mailings. """
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return

    async with SessionLocal() as session:
        rows = await broadcast_service.list_broadcasts(session, limit=10)

    if not rows:
        await message.answer("📭 Рассылок пока не было.")
        return

    lines = ["📢 <b>Последние рассылки</b>", ""]
    for b in rows:
        when = b.created_at.strftime("%d.%m.%Y %H:%M") if b.created_at else "—"
        lines.append(f"🕐 <b>{when}</b>")
        lines.append(f"📤 Доставлено: {b.sent} из {b.total} (пропущено {b.skipped})")
        lines.append(f"💬 {_preview_text(b.text, 120)}")
        lines.append("")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("promo"))
async def cmd_promo(message: Message) -> None:
    """ /promo <код> — redeem a promo code.

    For admins the same command creates a promo code:
    ``/promo <код> <сумма> [лимит] [срок_в_днях]``.
    """
    parts = (message.text or "").split()
    is_admin = settings.is_admin(message.from_user.id)

    if is_admin and len(parts) >= 3:
        await _admin_create_promo(message, parts)
        return

    if len(parts) < 2:
        if is_admin:
            await message.answer(
                "Формат: <code>/promo КОД СУММА [ЛИМИТ] [СРОК_В_ДНЯХ]</code>\n"
                "Пример: <code>/promo WELCOME 10 100 30</code>\n"
                "• <code>КОД</code> — текст промокода\n"
                "• <code>СУММА</code> — сколько TON начислить игроку\n"
                "• <code>ЛИМИТ</code> — сколько раз можно активировать (0 — без лимита)\n"
                "• <code>СРОК</code> — сколько дней действует (0 — бессрочно)",
                parse_mode="HTML",
            )
        else:
            await message.answer(
                "Формат: <code>/promo КОД</code>\n"
                "Введите промокод, чтобы получить TON на баланс.",
                parse_mode="HTML",
            )
        return

    code = parts[1]

    async with SessionLocal() as session:
        user = await economy.get_or_create_user(
            session, message.from_user.id, message.from_user.username
        )
        if user.is_banned:
            await message.answer(
                "🚫 Вы заблокированы в казино.\n"
                f"Причина: {user.ban_reason or 'не указана'}"
            )
            return

        res = await promo_service.redeem(session, user, code)
        if res.get("ok"):
            await session.commit()
            await message.answer(
                "🎉 <b>Промокод активирован!</b>\n"
                f"Начислено: <b>{fmt_ton(res.get('amount', 0))} TON</b>\n"
                f"Баланс: <b>{fmt_ton(res.get('balance', user.balance))} TON</b>",
                parse_mode="HTML",
            )
        else:
            await session.rollback()
            await message.answer(f"❌ {res.get('error')}")


async def _admin_create_promo(message: Message, parts: list[str]) -> None:
    """Create a promo code from ``/promo КОД СУММА [ЛИМИТ] [СРОК]``."""
    code = parts[1]
    try:
        amount = float(parts[2].replace(",", "."))
    except ValueError:
        await message.answer("❌ Неверная сумма. Формат: <code>/promo КОД СУММА [ЛИМИТ] [СРОК]</code>", parse_mode="HTML")
        return

    max_uses = 0
    if len(parts) > 3:
        try:
            max_uses = int(parts[3])
        except ValueError:
            await message.answer("❌ Неверный лимит использований")
            return

    valid_days = 0
    if len(parts) > 4:
        try:
            valid_days = int(parts[4])
        except ValueError:
            await message.answer("❌ Неверный срок действия (в днях)")
            return

    async with SessionLocal() as session:
        try:
            promo = await promo_service.create_promo(
                session, code, amount, max_uses, valid_days
            )
        except promo_service.PromoError as exc:
            await session.rollback()
            await message.answer(f"❌ {exc}")
            return
        await session.commit()

    limit_text = (
        "без лимита" if not promo.max_uses else f"{promo.max_uses} раз"
    )
    expires_text = (
        "бессрочно"
        if not promo.expires_at
        else promo.expires_at.strftime("%d.%m.%Y %H:%M")
    )
    await message.answer(
        "✅ <b>Промокод создан</b>\n\n"
        f"🎟 Код: <code>{promo.code}</code>\n"
        f"💰 Начисление: <b>{fmt_ton(promo.amount)} TON</b>\n"
        f"👥 Лимит: {limit_text}\n"
        f"⏳ Действует до: {expires_text}\n\n"
        "Игрок активирует его командой <code>/promo "
        f"{promo.code}</code>.",
        parse_mode="HTML",
    )


@router.message(Command("promos", "промокоды"))
async def cmd_promos(message: Message) -> None:
    """ /promos — list the active promo codes. Admin only. """
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return

    async with SessionLocal() as session:
        rows = await promo_service.list_promos(session, only_active=True)
        if not rows:
            await message.answer(
                "🎟 <b>Активных промокодов нет</b>\n\n"
                "Создать новый: <code>/promo КОД СУММА [ЛИМИТ] [СРОК_В_ДНЯХ]</code>"
            )
            return

        lines = ["🎟 <b>Активные промокоды:</b>", ""]
        for p in rows:
            limit = "∞" if not p.max_uses else f"{p.uses}/{p.max_uses}"
            if p.expires_at:
                expires = p.expires_at.strftime("%d.%m.%Y %H:%M")
            else:
                expires = "бессрочно"
            lines.append(
                f"<code>{p.code}</code> — {fmt_ton(p.amount)} TON\n"
                f"   Использовано: {limit} · до: {expires}"
            )
        lines.append("")
        lines.append("Выключить: <code>/promooff КОД</code>")
        await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("promooff", "промоотключить"))
async def cmd_promooff(message: Message) -> None:
    """ /promooff <код> — switch a promo code off. Admin only. """
    if not settings.is_admin(message.from_user.id):
        await message.answer("⛔ Нет доступа")
        return

    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer("Формат: <code>/promooff КОД</code>", parse_mode="HTML")
        return

    async with SessionLocal() as session:
        promo = await promo_service.deactivate_promo(session, parts[1])
        if promo is None:
            await session.rollback()
            await message.answer("❌ Промокод не найден")
            return
        await session.commit()

    await message.answer(
        f"🔕 Промокод <code>{promo.code}</code> выключен.\n"
        "Игроки больше не смогут его активировать.",
        parse_mode="HTML",
    )


async def set_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Открыть казино"),
            BotCommand(command="balance", description="Баланс"),
            BotCommand(command="deposit", description="Пополнить баланс"),
            BotCommand(command="cases", description="Кейсы"),
            BotCommand(command="games", description="Игры"),
            BotCommand(command="referral", description="Реферальная ссылка"),
            BotCommand(command="promo", description="Промокод"),
            BotCommand(command="help", description="Помощь"),
            BotCommand(command="admin", description="Админ-панель"),
            BotCommand(command="broadcast", description="Рассылка всем игрокам"),
        ]
    )


# --------------------------------------------------------------------------
# Deposits: Telegram Stars invoice
# --------------------------------------------------------------------------
@router.message(Command("deposit", "пополнить", "депозит"))
async def cmd_deposit(message: Message) -> None:
    """ /deposit [amount] — top up the balance. """
    parts = (message.text or "").split()
    amount = 10.0
    if len(parts) > 1:
        try:
            amount = float(parts[1].replace(",", "."))
        except ValueError:
            amount = 10.0

    try:
        q = deposit_service.quote(deposit_service.METHOD_STARS, amount)
    except deposit_service.DepositError as exc:
        await message.answer(f"❌ {exc}")
        return

    lines = [
        "💳 <b>Пополнение баланса</b>",
        "",
        f"⭐ <b>Telegram Stars</b> — {int(q.paid_amount)} ⭐ = {fmt_ton(q.amount_ton)} TON",
        f"🏦 <b>СБП</b> — {int(q.amount_ton * settings.SBP_RUB_PER_TON)} ₽ = {fmt_ton(q.amount_ton)} TON",
        f"🪙 <b>TON</b> — кошелёк <code>{settings.WALLET}</code>",
        "",
        "Пополнить можно в веб-приложении — вкладка «Пополнить».",
    ]
    await message.answer(
        "\n".join(lines),
        reply_markup=_webapp_kb("💳 Пополнить"),
        parse_mode="HTML",
    )


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    """Telegram asks whether the payment may go through.

    The amount is checked against the deposit row created in the web app, so
    a tampered invoice can never credit more than it paid for.
    """
    from bot.core.db.models import Deposit

    try:
        deposit_id = int(query.invoice_payload)
    except (TypeError, ValueError):
        await query.answer(ok=False, error_message="Некорректный платёж")
        return

    async with SessionLocal() as session:
        dep = await session.get(Deposit, deposit_id)
        if dep is None:
            await query.answer(ok=False, error_message="Пополнение не найдено")
            return
        if dep.status == "credited":
            await query.answer(ok=True)
            return
        expected_stars = int(
            deposit_service.quote(dep.method, dep.amount).paid_amount
        )
        if query.currency == "XTR" and query.total_amount != expected_stars:
            await query.answer(ok=False, error_message="Сумма не совпадает")
            return

    await query.answer(ok=True)


@router.message(F.successful_payment)
async def on_successful_payment(message: Message, payment: SuccessfulPayment) -> None:
    """Credit the balance once Telegram confirms the Stars payment."""
    from bot.core.db.models import Deposit

    try:
        deposit_id = int(payment.invoice_payload)
    except (TypeError, ValueError):
        return

    async with SessionLocal() as session:
        dep = await session.get(Deposit, deposit_id)
        if dep is None:
            return
        if dep.status != "credited":
            await deposit_service.credit_deposit(session, dep, "Telegram Stars")
            await session.commit()
        user = await economy.get_or_create_user(
            session, message.from_user.id, message.from_user.username
        )
        await message.answer(
            f"✅ <b>Пополнение зачислено!</b>\n"
            f"Начислено: <b>{fmt_ton(dep.amount + (dep.bonus or 0))} TON</b>\n"
            f"Баланс: <b>{fmt_ton(user.balance)} TON</b>",
            parse_mode="HTML",
        )
