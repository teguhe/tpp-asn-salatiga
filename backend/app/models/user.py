"""Model pengguna & matriks RBAC (`prd.md` §3, tabel `users`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONBType, TimestampMixin

USER_ROLES: tuple[str, ...] = (
    "super_admin",
    "admin_utama",
    "admin_kota",
    "admin_opd",
    "audit",
)


class User(Base, TimestampMixin):
    """Akun pengguna hasil sinkronisasi Google Sign-In / Firebase."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('super_admin','admin_utama','admin_kota','admin_opd','audit')",
            name="ck_users_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    firebase_uid: Mapped[str | None] = mapped_column(String(128), unique=True)
    email: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    photo_url: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    unit_id: Mapped[str | None] = mapped_column(String(50))
    custom_permissions: Mapped[Any] = mapped_column(
        JSONBType,
        server_default=text("'[]'::jsonb"),
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
