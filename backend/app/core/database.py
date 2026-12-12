"""Engine & session async SQLAlchemy untuk database PostgreSQL eksternal.

Database berada di luar Docker (lihat `agents.md`); kredensial dibaca
dari `.env` melalui `app.core.config.settings`.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow,
    pool_pre_ping=True,
    pool_recycle=1800,
)

SessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    """Dependency FastAPI: satu sesi database per request."""
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            logger.exception("Rollback transaksi database karena error.")
            raise


async def dispose_engine() -> None:
    """Tutup connection pool saat aplikasi berhenti."""
    await engine.dispose()
