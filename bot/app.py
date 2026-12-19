"""FastAPI application: REST API for the Telegram WebApp + static hosting."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from bot.core.auth import validate_init_data
from bot.core.config import BASE_DIR, settings
from bot.core.db.models import Case, TxType, User
from bot.core.db.session import SessionLocal, init_db
from bot.core.games import GAMES
from bot.core.routes.config import router as config_router
from bot.core.services import admin as admin_service
from bot.core.services import cases as case_service
from bot.core.services import economy, fairness
from bot.core.services import referral as referral_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("casino")

WEBAPP_DIR = BASE_DIR / "webapp"

app = FastAPI(title="Telegram Casino Bot", version="1.0.0")
app.include_router(config_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------
# Dependencies
# --------------------------------------------------------------------------
async def current_user(
    x_init_data: str | None = Header(default=None, alias="X-Init-Data"),
    authorization: str | None = Header(default=None),
) -> dict:
    """Authenticate the caller via Telegram WebApp initData."""
    init_data = x_init_data
    if not init_data and authorization and authorization.lower().startswith("bearer "):
        init_data = authorization[7:].strip()

    if not init_data:
        raise HTTPException(status_code=401, detail="initData is required")

    tg_user = validate_init_data(init_data)
    if not tg_user:
        raise HTTPException(status_code=401, detail="invalid initData")

    return tg_user


async def admin_user(
    x_init_data: str | None = Header(default=None, alias="X-Init-Data"),
    authorization: str | None = Header(default=None),
) -> dict:
    tg_user = await current_user(x_init_data, authorization)
    if not settings.is_admin(int(tg_user["id"])):
        raise HTTPException(status_code=403, detail="admin access required")
    return tg_user


async def _load_user(tg: dict) -> User:
    async with SessionLocal() as session:
        user = await economy.get_or_create_user(
            session,
            int(tg["id"]),
            tg.get("username"),
            tg.get("first_name"),
        )
        if user.is_banned:
            raise HTTPException(status_code=403, detail="banned")
        await session.commit()
        session.expunge_all()
        return user


def _user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "telegram_id": user.telegram_id,
        "username": user.username,
        "first_name": user.first_name,
        "balance": user.balance,
        "total_won": user.total_won,
        "total_wagered": user.total_wagered,
        "games_played": user.games_played,
        "cases_opened": user.cases_opened,
        "referral_code": user.referral_code,
        "is_banned": user.is_banned,
        "is_admin": settings.is_admin(user.telegram_id),
    }


# --------------------------------------------------------------------------
# Lifecycle
# --------------------------------------------------------------------------
@app.on_event("startup")
async def on_startup() -> None:
    await init_db()
    log.info("Database ready")


# --------------------------------------------------------------------------
# Public endpoints
# --------------------------------------------------------------------------
@app.get("/api/health")
async def health() -> dict:
    return {"ok": True, "ts": time.time()}


@app.get("/api/me")
async def me(tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    payload = _user_payload(user)
    async with SessionLocal() as session:
        status = await case_service.free_case_status(session, user)
        payload["free_case"] = status
    return payload


@app.get("/api/cases")
async def list_cases(tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        all_cases = await case_service.list_cases(session)
        status = await case_service.free_case_status(session, user)
        payload = []
        for c in all_cases:
            payload.append(
                {
                    "id": c.id,
                    "slug": c.slug,
                    "name": c.name,
                    "description": c.description,
                    "price": c.price,
                    "is_free": c.is_free,
                    "emoji": c.emoji,
                    "image": c.image,
                    "items": [
                        {
                            "id": i.id,
                            "name": i.name,
                            "emoji": i.emoji,
                            "image": i.image,
                            "value": i.value,
                            "chance": i.chance,
                            "is_rare": i.is_rare,
                        }
                        for i in c.items
                    ],
                }
            )
    return {"cases": payload, "free_case": status}


class OpenCaseBody(BaseModel):
    slug: str = Field(min_length=1, max_length=64)


@app.post("/api/cases/open")
async def open_case(body: OpenCaseBody, tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(
            session, int(tg["id"]), tg.get("username"), tg.get("first_name")
        )
        case = await case_service.get_case(session, body.slug)
        if case is None or not case.is_active:
            raise HTTPException(status_code=404, detail="case not found")

        err = economy.validate_bet(u.balance, case.price) if case.price else None
        if err:
            raise HTTPException(status_code=400, detail=err)

        try:
            result = await case_service.open_case(session, u, case)
        except case_service.CaseCooldown as exc:
            raise HTTPException(
                status_code=429, detail=f"Кейс будет доступен через {exc.seconds_left} сек."
            ) from exc
        except economy.NotEnoughBalance as exc:
            raise HTTPException(status_code=400, detail="Недостаточно средств") from exc

        await session.commit()
        return {
            "prize": {
                "name": result.item_name,
                "emoji": result.item_emoji,
                "image": result.item_image,
                "value": result.value,
                "is_rare": result.is_rare,
                "seed": result.seed,
            },
            "case": {"name": result.case_name, "was_free": result.was_free},
            "balance": u.balance,
        }


@app.get("/api/history")
async def history(
    limit: int = Query(default=20, ge=1, le=100), tg: dict = Depends(current_user)
) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        opens = await case_service.case_open_history(session, user.id, limit)
        return {
            "items": [
                {
                    "prize_name": o.prize_name,
                    "prize_value": o.prize_value,
                    "price_paid": o.price_paid,
                    "prize_image": o.prize_image,
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                }
                for o in opens
            ]
        }


# --------------------------------------------------------------------------
# Referral / promo / inventory
# --------------------------------------------------------------------------
@app.get("/api/referral")
async def get_referral(tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        stats = await referral_service.referral_stats(session, u)
    link = f"https://t.me/{settings.BOT_USERNAME}?start=ref_{user.referral_code}"
    return {
        "code": user.referral_code,
        "link": link,
        "invited": stats["invited"],
        "earned": stats["earned"],
    }


class ReferralBody(BaseModel):
    code: str = Field(min_length=1, max_length=32)


@app.post("/api/referral")
async def bind_referral(body: ReferralBody, tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        res = await referral_service.apply_referral(session, u, body.code)
        await session.commit()
    return res


class PromoBody(BaseModel):
    code: str = Field(min_length=1, max_length=64)


@app.post("/api/promo")
async def redeem_promo(body: PromoBody, tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        res = await referral_service.redeem_promo(session, u, body.code)
        await session.commit()
    return res


@app.get("/api/inventory")
async def get_inventory(tg: dict = Depends(current_user)) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        items = await referral_service.inventory(session, u)
    return {"items": items}


class WithdrawBody(BaseModel):
    amount: int = Field(ge=1)
    destination: str = Field(min_length=4, max_length=128)


@app.post("/api/withdraw")
async def request_withdraw(
    body: WithdrawBody, tg: dict = Depends(current_user)
) -> dict:
    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        try:
            row = await referral_service.create_withdrawal(
                session, u, body.amount, body.destination
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await session.commit()
    return {"id": row.id, "status": row.status, "balance": user.balance}


# --------------------------------------------------------------------------
# Games
# --------------------------------------------------------------------------
@app.get("/api/games")
async def list_games(tg: dict = Depends(current_user)) -> dict:
    return {
        "games": [
            {
                "id": gid,
                "name": meta["name"],
                "emoji": meta["emoji"],
                "description": meta["description"],
            }
            for gid, meta in GAMES.items()
        ],
        "min_bet": settings.MIN_BET,
        "max_bet": settings.MAX_BET,
        "house_edge": settings.HOUSE_EDGE,
    }


class BetBody(BaseModel):
    game: str
    bet: float = Field(ge=0)
    choice: int | None = None
    target: float | None = None
    mines: int | None = None
    kind: str | None = None
    value: int | None = None


@app.post("/api/games/start")
async def game_start(body: BetBody, tg: dict = Depends(current_user)) -> dict:
    game = GAMES.get(body.game)
    if game is None:
        raise HTTPException(status_code=404, detail="unknown game")
    mod = game["module"]

    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        err = economy.validate_bet(u.balance, body.bet)
        if err:
            raise HTTPException(status_code=400, detail=err)

        try:
            if body.game == "shells":
                result = await mod.start(session, u, body.bet, body.choice or 0)
            elif body.game == "crane":
                result = await mod.start(session, u, body.bet)
            elif body.game == "roulette":
                result = await mod.spin(
                    session, u, body.bet, body.kind or "red", body.value
                )
            elif body.game == "rocket":
                result = await mod.start(session, u, body.bet)
            elif body.game == "mines":
                result = await mod.start(session, u, body.bet, body.mines or 3)
            elif body.game == "upgrader":
                result = await mod.start(
                    session, u, body.bet, body.target or 2.0
                )
            else:
                raise HTTPException(status_code=400, detail="unsupported action")
        except economy.NotEnoughBalance as exc:
            raise HTTPException(status_code=400, detail="Недостаточно средств") from exc

        await session.commit()
        result["balance"] = u.balance
        return result


class ActionBody(BaseModel):
    game: str
    action: str
    round_id: int | None = None
    value: float | None = None
    tile: int | None = None


@app.post("/api/games/action")
async def game_action(body: ActionBody, tg: dict = Depends(current_user)) -> dict:
    game = GAMES.get(body.game)
    if game is None:
        raise HTTPException(status_code=404, detail="unknown game")
    mod = game["module"]

    user = await _load_user(tg)
    async with SessionLocal() as session:
        u = await economy.get_or_create_user(session, int(tg["id"]))
        try:
            if body.game == "shells" and body.action == "reveal":
                result = await mod.reveal(session, u, body.round_id or 0, _rand3())
            elif body.game == "crane" and body.action == "stop":
                result = await mod.stop(session, u, body.round_id or 0, body.value or 0.0)
            elif body.game == "rocket" and body.action == "cashout":
                result = await mod.cashout(
                    session, u, body.round_id or 0, body.value or 1.0
                )
            elif body.game == "rocket" and body.action == "crash":
                result = await mod.crash(session, u, body.round_id or 0)
            elif body.game == "mines" and body.action == "open":
                result = await mod.open_tile(session, u, body.round_id or 0, body.tile or 0)
            elif body.game == "mines" and body.action == "cashout":
                result = await mod.cashout(session, u, body.round_id or 0)
            else:
                raise HTTPException(status_code=400, detail="unsupported action")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        await session.commit()
        result["balance"] = u.balance
        return result


def _rand3() -> int:
    import secrets

    return secrets.randbelow(3)


# --------------------------------------------------------------------------
# Fairness / verification
# --------------------------------------------------------------------------
@app.get("/api/fairness")
async def fairness_info(tg: dict = Depends(current_user)) -> dict:
    async with SessionLocal() as session:
        server_seed = await fairness.get_server_seed(session)
        client_seed = await fairness.get_client_seed(session, int(tg["id"]))
    return {"server_seed_hash": _hash(server_seed), "client_seed": client_seed}


def _hash(value: str) -> str:
    import hashlib

    return hashlib.sha256(value.encode()).hexdigest()


# --------------------------------------------------------------------------
# Admin panel API
# --------------------------------------------------------------------------
@app.get("/api/admin/dashboard")
async def admin_dashboard(tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        return await admin_service.dashboard(session)


@app.get("/api/admin/users")
async def admin_users(
    q: str = Query(default=""), tg: dict = Depends(admin_user)
) -> dict:
    async with SessionLocal() as session:
        users = await admin_service.search_users(session, q)
        return {
            "users": [
                {
                    "id": u.id,
                    "telegram_id": u.telegram_id,
                    "username": u.username,
                    "first_name": u.first_name,
                    "balance": u.balance,
                    "total_won": u.total_won,
                    "total_wagered": u.total_wagered,
                    "is_banned": u.is_banned,
                    "created_at": u.created_at.isoformat() if u.created_at else None,
                    "last_seen": u.last_seen.isoformat() if u.last_seen else None,
                }
                for u in users
            ]
        }


@app.get("/api/admin/users/{user_id}")
async def admin_user_detail(user_id: int, tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="user not found")
        return await admin_service.user_detail(session, user)


class BalanceBody(BaseModel):
    amount: int
    note: str = "admin balance change"


@app.post("/api/admin/users/{user_id}/balance")
async def admin_change_balance(
    user_id: int, body: BalanceBody, tg: dict = Depends(admin_user)
) -> dict:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="user not found")
        balance = await admin_service.change_balance(
            session, user, body.amount, body.note
        )
        await session.commit()
        return {"balance": balance}


class BanBody(BaseModel):
    banned: bool
    reason: str = ""


@app.post("/api/admin/users/{user_id}/ban")
async def admin_ban(
    user_id: int, body: BanBody, tg: dict = Depends(admin_user)
) -> dict:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="user not found")
        await admin_service.set_ban(session, user, body.banned, body.reason)
        await session.commit()
        return {"is_banned": user.is_banned}


@app.get("/api/admin/cases")
async def admin_cases(tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        cases = await case_service.list_cases(session, only_active=False)
        return {
            "cases": [
                {
                    "id": c.id,
                    "slug": c.slug,
                    "name": c.name,
                    "description": c.description,
                    "price": c.price,
                    "is_free": c.is_free,
                    "emoji": c.emoji,
                    "image": c.image,
                    "is_active": c.is_active,
                    "sort_order": c.sort_order,
                    "items": [
                        {
                            "id": i.id,
                            "name": i.name,
                            "emoji": i.emoji,
                            "image": i.image,
                            "value": i.value,
                            "chance": i.chance,
                            "is_rare": i.is_rare,
                        }
                        for i in c.items
                    ],
                }
                for c in cases
            ]
        }


class CaseItemBody(BaseModel):
    name: str
    emoji: str = "🎁"
    image: str | None = None
    value: int = 0
    chance: float = 10.0
    is_rare: bool = False


class CaseBody(BaseModel):
    slug: str
    name: str
    description: str = ""
    price: int = 0
    is_free: bool = False
    emoji: str = "🎁"
    image: str | None = None
    sort_order: int = 0
    is_active: bool = True
    items: list[CaseItemBody] = []


@app.post("/api/admin/cases")
async def admin_save_case(body: CaseBody, tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        try:
            case = await admin_service.upsert_case(session, body.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await session.commit()
        return {"id": case.id, "slug": case.slug}


@app.get("/api/admin/drops")
async def admin_drops(tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        drops = await admin_service.list_drops(session)
        return {
            "drops": [
                {
                    "id": d.id,
                    "name": d.name,
                    "emoji": d.emoji,
                    "image": d.image,
                    "value": d.value,
                    "chance": d.chance,
                    "tier": d.tier,
                    "is_active": d.is_active,
                }
                for d in drops
            ]
        }


class DropBody(BaseModel):
    name: str
    emoji: str = "🗑"
    image: str | None = None
    value: int = 0
    chance: float = 10.0
    tier: str = "common"
    is_active: bool = True


@app.post("/api/admin/drops")
async def admin_save_drop(body: DropBody, tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        try:
            drop = await admin_service.upsert_drop(session, body.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await session.commit()
        return {"id": drop.id}


@app.delete("/api/admin/drops/{drop_id}")
async def admin_delete_drop(drop_id: int, tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        ok = await admin_service.delete_drop(session, drop_id)
        await session.commit()
        return {"deleted": ok}


@app.get("/api/admin/settings")
async def admin_get_settings(tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        out = {}
        for key in ("house_edge", "min_bet", "max_bet", "free_case_cooldown_hours"):
            out[key] = await admin_service.get_setting(session, key, "")
        return out


class SettingBody(BaseModel):
    key: str
    value: str


@app.post("/api/admin/settings")
async def admin_set_setting(
    body: SettingBody, tg: dict = Depends(admin_user)
) -> dict:
    async with SessionLocal() as session:
        await admin_service.set_setting(session, body.key, body.value)
        await session.commit()
        return {"key": body.key, "value": body.value}


@app.post("/api/admin/rotate-seed")
async def admin_rotate_seed(tg: dict = Depends(admin_user)) -> dict:
    async with SessionLocal() as session:
        old = await fairness.rotate_server_seed(session)
        await session.commit()
        return {"old_seed": old}


@app.post("/api/admin/notify")
async def admin_notify(tg: dict = Depends(admin_user)) -> dict:
    """Send a test message to every admin so the deployment can be verified
    from inside Telegram."""
    from aiogram import Bot

    from bot.handlers import _webapp_kb

    sent, failed = [], []
    async with Bot(token=settings.BOT_TOKEN) as bot:
        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(
                    admin_id,
                    "🎰 <b>✅ Тест: бот на связи.</b>\n\n"
                    f"WebApp: <code>{settings.WEBAPP_URL.rstrip('/')}/webapp/index.html</code>",
                    reply_markup=_webapp_kb(),
                    parse_mode="HTML",
                )
                sent.append(admin_id)
            except Exception as exc:  # pragma: no cover
                failed.append(f"{admin_id}: {exc}")
    return {"sent": sent, "failed": failed}


# --------------------------------------------------------------------------
# Static web app
# --------------------------------------------------------------------------
@app.get("/")
async def root() -> FileResponse:
    return FileResponse(WEBAPP_DIR / "index.html")


if WEBAPP_DIR.exists():
    app.mount("/webapp", StaticFiles(directory=str(WEBAPP_DIR), html=True), name="webapp")


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "internal server error"})
