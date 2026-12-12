"""Environment Alembic untuk database PostgreSQL eksternal (async).

URL database diambil dari konfigurasi aplikasi (`.env`), bukan
di-hardcode di `alembic.ini`.
"""

from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from app.models import Base
from sqlalchemy import pool
from sqlalchemy.engine import Connection

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def get_database_url() -> str:
    """Ambil URL database dari environment, fallback ke settings aplikasi.

    Environment lebih diutamakan agar migrasi dapat dijalankan pada
    pipeline CI tanpa memuat seluruh dependency aplikasi (mis. driver
    asyncpg tidak dibutuhkan pada mode offline `--sql`).
    """
    url = os.getenv("DATABASE_URL")

    if url:
        return url

    from app.core.config import settings

    return settings.database_url


database_url = get_database_url()

# `%` harus di-escape agar tidak dianggap interpolasi ConfigParser.
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Mode offline: hasilkan SQL tanpa koneksi database (`--sql`)."""
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # Import lazy: mode offline (`--sql`) tidak butuh driver async/greenlet.
    from sqlalchemy.ext.asyncio import async_engine_from_config

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
