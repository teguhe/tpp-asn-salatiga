"""Test lifecycle engine/session factory database (regresi bug nyata).

Bug historis: `get_session_factory()` memakai `AsyncSession` yang hanya
diimpor saat TYPE_CHECKING sehingga `NameError` saat pertama kali
dipanggil pada runtime (ditemukan lewat uji PostgreSQL nyata).
"""

from __future__ import annotations

import asyncio

from app.core.database import dispose_engine, get_engine, get_session_factory


class TestEngineLifecycle:
    def test_engine_dibuat_dan_di_cache(self) -> None:
        engine = get_engine()

        assert engine is not None
        assert get_engine() is engine

        asyncio.run(dispose_engine())

    def test_session_factory_terbentuk(self) -> None:
        factory = get_session_factory()

        assert factory is not None
        assert callable(factory)
        assert get_session_factory() is factory

        asyncio.run(dispose_engine())

    def test_dispose_mereset_state(self) -> None:
        first_engine = get_engine()

        asyncio.run(dispose_engine())

        second_engine = get_engine()

        assert second_engine is not first_engine

        asyncio.run(dispose_engine())
