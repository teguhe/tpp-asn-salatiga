"""Basis deklaratif SQLAlchemy 2.0 beserta konvensi penamaan constraint.

Konvensi penamaan wajib agar migrasi Alembic deterministik dan mudah
di-rollback (lihat rekomendasi resmi Alembic).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, MetaData, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Konvensi penamaan constraint/index.
# Catatan: nama FK sengaja TANPA nama tabel rujukan agar tetap di bawah
# batas 63 karakter identifier PostgreSQL.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}

# JSONB di PostgreSQL, fallback JSON generik (mis. untuk SQLite saat test).
JSONBType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    """Base deklaratif seluruh model e-TPP ASN."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    def as_dict(self) -> dict[str, Any]:
        """Representasi dict sederhana (untuk audit/logging)."""
        return {column.name: getattr(self, column.name) for column in self.__table__.columns}


class TimestampMixin:
    """Kolom `created_at` & `updated_at` bergaya `TIMESTAMPTZ DEFAULT NOW()`."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
