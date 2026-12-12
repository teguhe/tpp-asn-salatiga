"""Dependency FastAPI untuk autentikasi, RBAC, dan guard global.

Aturan keamanan (`agents.md` §1.3) ditegakkan DI SINI (backend), bukan
hanya di UI:
- Validasi Periode Maksimal
- Hard-Lock PTKP (Phase 4)
- Anti-Pencairan Ganda (Phase 4)
- Maintenance Mode
- RBAC + kepemilikan `unit_id` untuk Admin OPD
"""

from __future__ import annotations

import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import (
    BadRequestError,
    ForbiddenError,
    UnauthorizedError,
)
from app.core.security import decode_access_token
from app.models.api_key import ApiKey
from app.models.user import User
from app.services.api_key_service import authenticate_api_key
from app.services.settings_service import get_max_period, is_maintenance_mode

logger = logging.getLogger(__name__)

PERIODE_REGEX = re.compile(r"^\d{4}-(0[1-9]|1[0-4])$")

# Peran yang boleh menembus maintenance mode.
MAINTENANCE_BYPASS_ROLES = frozenset({"super_admin", "admin_utama"})

# Peran dengan akses penuh lintas OPD.
GLOBAL_SCOPE_ROLES = frozenset({"super_admin", "admin_utama", "admin_kota", "audit"})

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="JWT akses (hasil `/api/v1/auth/google-login`).",
)


# ======================================================================
# Helper murni (mudah diuji tanpa database)
# ======================================================================
def role_is_allowed(user_role: str | None, allowed_roles: tuple[str, ...] | frozenset[str]) -> bool:
    """True bila peran pengguna termasuk yang diizinkan."""
    return user_role is not None and user_role in allowed_roles


def permission_granted(user_role: str | None, permissions: Any, permission: str) -> bool:
    """True bila peran/persetujuan kustom memiliki `permission`."""
    if user_role in {"super_admin", "admin_utama"}:
        return True

    if user_role != "admin_kota":
        return False

    if isinstance(permissions, dict):
        return bool(permissions.get(permission, False))

    if isinstance(permissions, list | tuple | set):
        return permission in permissions

    return False


def maintenance_allowed(user_role: str | None, *, is_maintenance: bool) -> bool:
    """True bila pengguna boleh melewati maintenance mode."""
    if not is_maintenance:
        return True

    return user_role in MAINTENANCE_BYPASS_ROLES


def validate_period_format(periode: str) -> str:
    """Validasi format `YYYY-MM` (01–12) atau `YYYY-13`/`YYYY-14`."""
    if not periode or not PERIODE_REGEX.match(periode):
        raise BadRequestError(
            "Format periode tidak valid. Gunakan `YYYY-MM` dengan bulan 01–12, "
            "13 (TPP THR), atau 14 (TPP 13).",
        )

    return periode


def get_client_ip(request: Request) -> str | None:
    """Ambil IP klien (hormati `X-Forwarded-For` dari Nginx)."""
    forwarded = request.headers.get("x-forwarded-for")

    if forwarded:
        return forwarded.split(",")[0].strip()

    return request.client.host if request.client else None


# ======================================================================
# Autentikasi
# ======================================================================
async def _get_or_create_mock_user(db: AsyncSession) -> User:
    """Pengguna mock untuk pengembangan lokal (mode Firebase mock)."""
    email = settings.mock_user_email.lower()
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            firebase_uid="mock-super-admin",
            email=email,
            full_name=settings.mock_user_name,
            role="super_admin",
            unit_id=None,
            custom_permissions=[],
            is_active=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        logger.warning("Pengguna MOCK dibuat untuk pengembangan: %s", email)

    return user


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolusi pengguna aktif dari Bearer token (atau mode mock)."""
    if credentials is None:
        if settings.firebase_mock_mode:
            return await _get_or_create_mock_user(db)

        raise UnauthorizedError("Header Authorization wajib diisi.")

    payload = decode_access_token(credentials.credentials)
    subject = payload.get("sub")

    if subject is None:
        raise UnauthorizedError("Token tidak memuat identitas pengguna.")

    try:
        user_id = int(subject)
    except (TypeError, ValueError) as exc:
        raise UnauthorizedError("Token tidak memuat identitas pengguna yang valid.") from exc

    user = await db.get(User, user_id)

    if user is None:
        raise UnauthorizedError("Pengguna tidak ditemukan.")

    if not user.is_active:
        raise ForbiddenError("Akun Anda belum diaktifkan oleh Administrator.")

    return user


CurrentUser = Depends(get_current_user)


# ======================================================================
# RBAC
# ======================================================================
def require_roles(*roles: str) -> Callable[..., Awaitable[User]]:
    """Dependency factory: batasi endpoint pada peran tertentu."""
    allowed = frozenset(roles)

    async def dependency(user: User = Depends(get_current_user)) -> User:
        if not role_is_allowed(user.role, allowed):
            raise ForbiddenError(
                f"Akses ditolak. Endpoint ini hanya untuk: {', '.join(sorted(allowed))}.",
            )

        return user

    return dependency


def require_permission(permission: str) -> Callable[..., Awaitable[User]]:
    """Dependency factory: cek checklist akses menu (Admin Kota kustom)."""

    async def dependency(user: User = Depends(get_current_user)) -> User:
        if not permission_granted(user.role, user.custom_permissions, permission):
            raise ForbiddenError(f"Anda tidak memiliki akses menu '{permission}'.")

        return user

    return dependency


def require_unit_scope(unit_id: str) -> Callable[..., Awaitable[User]]:
    """Dependency factory: Admin OPD hanya boleh mengakses OPD-nya sendiri."""

    async def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role in GLOBAL_SCOPE_ROLES:
            return user

        if user.role == "admin_opd" and user.unit_id == unit_id:
            return user

        raise ForbiddenError("Anda tidak berhak mengakses data OPD lain.")

    return dependency


# ======================================================================
# Guard global
# ======================================================================
async def maintenance_guard(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Blokir seluruh operasi saat maintenance (kecuali Super Admin/Admin Utama)."""
    from app.core.exceptions import ServiceUnavailableError

    maintenance_active = await is_maintenance_mode(db)

    if not maintenance_allowed(user.role, is_maintenance=maintenance_active):
        raise ServiceUnavailableError(
            "Aplikasi sedang dalam mode maintenance. Silakan coba beberapa saat lagi.",
        )

    return user


async def ensure_period_within_max(db: AsyncSession, periode: str) -> str:
    """Pastikan periode tidak melewati Periode Maksimal (hard-gate)."""
    validate_period_format(periode)
    max_period = await get_max_period(db)

    if periode > max_period:
        raise BadRequestError(
            f"Periode {periode} melewati Periode Maksimal yang ditetapkan ({max_period}).",
        )

    return periode


# ======================================================================
# Outbound API (X-API-Key)
# ======================================================================
def require_api_key(scope: str) -> Callable[..., Awaitable[ApiKey]]:
    """Dependency factory: validasi `X-API-Key` + scope Outbound API."""

    async def dependency(
        request: Request,
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
        db: AsyncSession = Depends(get_db),
    ) -> ApiKey:
        api_key = await authenticate_api_key(db, raw_key=x_api_key or "", required_scope=scope)
        request.state.api_key = api_key

        return api_key

    return dependency
