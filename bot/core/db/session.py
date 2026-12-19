"""Async SQLAlchemy engine / session helpers."""
from __future__ import annotations

from collections.abc import AsyncIterator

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
    await seed_defaults()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def seed_defaults() -> None:
    """Insert starter cases / drops on first boot."""
    from bot.core.db.models import Case, CaseItem, GachaDrop
    from bot.core.services.seed_data import DEFAULT_CASES, DEFAULT_DROPS

    async with SessionLocal() as session:
        have_case = await session.scalar(
            __import__("sqlalchemy").select(Case.id).limit(1)
        )
        if not have_case:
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

        have_drop = await session.scalar(
            __import__("sqlalchemy").select(GachaDrop.id).limit(1)
        )
        if not have_drop:
            for d in DEFAULT_DROPS:
                session.add(GachaDrop(**d))

        await session.commit()
