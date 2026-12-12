"""Fixture test integrasi PostgreSQL.

Test integrasi hanya berjalan bila env `TPP_TEST_DATABASE_URL` diset
(mis. `postgresql+asyncpg://tpp_app:...@127.0.0.1:5432/tpp_asn_salatiga`).
Setiap test dibungkus transaksi yang di-ROLLBACK, sehingga data uji tidak
mencemari database pembangunan.
"""

from __future__ import annotations

import os

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

TEST_DATABASE_URL = os.getenv("TPP_TEST_DATABASE_URL")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Lewati test integrasi bila database uji tidak dikonfigurasi."""
    if TEST_DATABASE_URL:
        return

    skip = pytest.mark.skip(
        reason="TPP_TEST_DATABASE_URL tidak diset — test integrasi PostgreSQL dilewati.",
    )

    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest_asyncio.fixture
async def integration_engine():
    """Engine async ke database uji (per-test, tanpa pool)."""
    if not TEST_DATABASE_URL:
        pytest.skip("Database uji tidak dikonfigurasi.")

    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)

    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db(integration_engine) -> AsyncSession:
    """Sesi terisolasi dengan transaksi yang selalu di-rollback."""
    async with integration_engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(bind=connection, expire_on_commit=False)

        # Pastikan skema sudah dimigrasikan.
        await session.execute(text("SELECT 1 FROM pengajuan_master LIMIT 1"))

        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
