"""Telegram bot handlers: menu, balance, cases, games, referral, admin."""
from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BotCommand,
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
from bot.core.services import cases as case_service
from bot.core.services import deposits as deposit_service
from bot.core.services import economy
from bot.core.services import referral as referral_service

log = logging.getLogger(__name__)
router = Router()

_bot_ref: Bot | None = None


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


async def set_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Открыть казино"),
            BotCommand(command="balance", description="Баланс"),
            BotCommand(command="deposit", description="Пополнить баланс"),
            BotCommand(command="cases", description="Кейсы"),
            BotCommand(command="games", description="Игры"),
            BotCommand(command="referral", description="Реферальная ссылка"),
            BotCommand(command="help", description="Помощь"),
            BotCommand(command="admin", description="Админ-панель"),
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
