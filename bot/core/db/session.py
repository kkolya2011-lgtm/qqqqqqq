"""Async SQLAlchemy engine / session helpers."""
from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from bot.core.config import settings
from bot.core.db.models import Base

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    pool_pre_ping=True,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    """Create tables and seed default content."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _add_missing_columns()
    await seed_defaults()
    await _backfill_inventory()


# Columns added after the first release.  ``create_all`` only creates missing
# tables, so an existing deployment needs the new columns to be added by hand.
MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    # (table, column, column definition)
    ("promo_codes", "expires_at", "DATETIME"),
)


async def _add_missing_columns() -> None:
    """Add columns that were introduced after a table was first created.

    The statements are idempotent: a column that is already there is skipped,
    so restarting the bot never breaks an existing database.
    """
    import sqlalchemy as sa

    log = __import__("logging").getLogger(__name__)

    for table, column, definition in MIGRATIONS:
        try:
            async with engine.begin() as conn:
                await conn.execute(
                    sa.text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                )
            log.info("Added column %s.%s", table, column)
        except Exception as exc:  # pragma: no cover - the column exists
            message = str(exc).lower()
            if "duplicate" in message or "already exists" in message:
                continue
            log.warning("Could not add column %s.%s: %s", table, column, exc)


async def _backfill_inventory() -> None:
    """Give players the drops they won before the inventory existed."""
    from bot.core.services import inventory as inventory_service

    try:
        async with SessionLocal() as session:
            count = await inventory_service.backfill_from_history(session)
            if count:
                await session.commit()
    except Exception as exc:  # pragma: no cover
        log = __import__("logging").getLogger(__name__)
        log.warning("Inventory backfill failed: %s", exc)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


SEED_VERSION_FILE = Path(__file__).resolve().parent.parent / "seed_version.txt"


def _read_seed_version() -> str:
    """Version stamp of the current seed content.

    Bump the file whenever cases, chances, prices or images change so that
    existing deployments re-seed on the next restart.
    """
    try:
        return SEED_VERSION_FILE.read_text(encoding="utf-8").strip() or "0"
    except OSError:
        return "0"


async def seed_defaults() -> None:
    """Insert starter cases / drops on first boot.

    The seed carries a version stamp, so an existing deployment picks up a
    redesigned economy (new prices, chances, images) on restart while user
    balances and open history stay intact.
    """
    import sqlalchemy as sa

    from bot.core.db.models import Case, CaseItem, GachaDrop, Setting
    from bot.core.services.seed_data import DEFAULT_CASES, DEFAULT_DROPS

    async with SessionLocal() as session:
        have_case = await session.scalar(sa.select(Case.id).limit(1))
        seed_version = _read_seed_version()
        stamped = await session.scalar(
            sa.select(Setting.value).where(Setting.key == "seed_version")
        )
        needs_reseed = bool(have_case) and stamped != seed_version

        if not have_case or needs_reseed:
            if needs_reseed:
                # Wipe the old content but keep user balances and history.
                await session.execute(sa.delete(CaseItem))
                await session.execute(sa.delete(Case))
                await session.execute(sa.delete(GachaDrop))
                await session.flush()
            for c in DEFAULT_CASES:
                case = Case(
                    slug=c["slug"],
                    name=c["name"],
                    description=c["description"],
                    price=c["price"],
                    is_free=c["is_free"],
                    emoji=c["emoji"],
                    image=c.get("image"),
                    sort_order=c["sort_order"],
                )
                case.items = [
                    CaseItem(
                        name=i["name"],
                        emoji=i["emoji"],
                        image=i.get("image"),
                        value=i["value"],
                        chance=i["chance"],
                        is_rare=i.get("is_rare", False),
                        sort_order=idx,
                    )
                    for idx, i in enumerate(c["items"])
                ]
                session.add(case)

        have_drop = await session.scalar(sa.select(GachaDrop.id).limit(1))
        if not have_drop or needs_reseed:
            for d in DEFAULT_DROPS:
                session.add(GachaDrop(**d))

        if stamped is None or needs_reseed:
            session.add(Setting(key="seed_version", value=seed_version))

        await session.commit()
