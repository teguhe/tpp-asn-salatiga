"""Engine & session async SQLAlchemy untuk database PostgreSQL eksternal.

Pembuatan engine bersifat *lazy* agar modul dapat diimpor pada lingkungan
yang tidak memiliki driver `asyncpg` (mis. unit test, dokumen migrasi).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from app.core.config import settings

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

logger = logging.getLogger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Buat/buka engine async sekali per proses."""
    global _engine

    if _engine is None:
        from sqlalchemy.ext.asyncio import create_async_engine

        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_pre_ping=True,
            pool_recycle=1800,
        )

    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Factory session async (di-cache per proses)."""
    global _session_factory

    if _session_factory is None:
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    return _session_factory


async def get_db() -> AsyncIterator[AsyncSession]:
    """Dependency FastAPI: satu sesi database per request."""
    session_factory = get_session_factory()

    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            logger.exception("Rollback transaksi database karena error.")
            raise


async def dispose_engine() -> None:
    """Tutup connection pool saat aplikasi berhenti."""
    global _engine, _session_factory

    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
