"""Service pengguna: sinkronisasi login Firebase & manajemen akun."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.models.user import User
from app.schemas.auth import UserUpdateRequest
from app.services.firebase import FirebaseIdentity

logger = logging.getLogger(__name__)

ALLOWED_ROLES = {"super_admin", "admin_utama", "admin_kota", "admin_opd", "audit"}


async def upsert_firebase_user(db: AsyncSession, identity: FirebaseIdentity) -> User:
    """Buat/perbarui pengguna dari identitas Firebase (login).

    Aturan (`prd.md` §3): `teguhe@gmail.com` otomatis `super_admin` aktif;
    akun baru lain berstatus nonaktif menunggu persetujuan.
    """
    result = await db.execute(select(User).where(User.email == identity.email))
    user = result.scalar_one_or_none()
    now = datetime.now(UTC)
    is_super_admin = identity.email.lower() == settings.super_admin_email.lower()

    if user is None:
        user = User(
            firebase_uid=identity.uid,
            email=identity.email,
            full_name=identity.full_name or identity.email.split("@")[0],
            photo_url=identity.photo_url,
            role="super_admin" if is_super_admin else "admin_opd",
            unit_id=None,
            custom_permissions=[],
            is_active=is_super_admin,
            last_login_at=now,
        )
        db.add(user)
        logger.info("Pengguna baru terdaftar: %s (aktif=%s)", identity.email, is_super_admin)
    else:
        user.full_name = identity.full_name or user.full_name
        user.photo_url = identity.photo_url or user.photo_url
        user.firebase_uid = identity.uid or user.firebase_uid
        user.last_login_at = now

        if is_super_admin and (user.role != "super_admin" or not user.is_active):
            user.role = "super_admin"
            user.is_active = True
            logger.warning("Akun super admin dipulihkan: %s", identity.email)

    await db.commit()
    await db.refresh(user)

    return user


async def list_users(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    unit_id: str | None = None,
) -> tuple[list[User], int]:
    """Daftar pengguna dengan filter & paginasi."""
    conditions = []

    if search:
        pattern = f"%{search}%"
        conditions.append(User.full_name.ilike(pattern) | User.email.ilike(pattern))

    if role:
        conditions.append(User.role == role)

    if is_active is not None:
        conditions.append(User.is_active.is_(is_active))

    if unit_id:
        conditions.append(User.unit_id == unit_id)

    count_query = select(func.count()).select_from(User)

    if conditions:
        count_query = count_query.where(*conditions)

    total = int((await db.execute(count_query)).scalar_one())

    query = select(User).order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(
        page_size,
    )

    if conditions:
        query = query.where(*conditions)

    items = list((await db.execute(query)).scalars().all())

    return items, total


async def get_user_or_404(db: AsyncSession, user_id: int) -> User:
    """Ambil pengguna atau lempar 404."""
    user = await db.get(User, user_id)

    if user is None:
        raise NotFoundError("Pengguna tidak ditemukan.")

    return user


async def update_user(
    db: AsyncSession,
    *,
    user_id: int,
    payload: UserUpdateRequest,
    actor: User,
) -> User:
    """Perbarui akun pengguna (role, unit, permission, status aktif)."""
    user = await get_user_or_404(db, user_id)

    if payload.role is not None:
        if payload.role not in ALLOWED_ROLES:
            raise BadRequestError("Role tidak dikenal.")

        is_primary_admin = user.email.lower() == settings.super_admin_email.lower()

        if is_primary_admin and payload.role != "super_admin":
            raise BadRequestError("Akun super admin utama tidak boleh diturunkan perannya.")

        user.role = payload.role

    if payload.full_name is not None:
        user.full_name = payload.full_name

    if payload.unit_id is not None:
        user.unit_id = payload.unit_id or None

    if payload.custom_permissions is not None:
        user.custom_permissions = payload.custom_permissions

    if payload.is_active is not None:
        if user.email.lower() == settings.super_admin_email.lower() and not payload.is_active:
            raise BadRequestError("Akun super admin utama tidak boleh dinonaktifkan.")

        user.is_active = payload.is_active

    user.updated_at = datetime.now(UTC)

    await db.commit()
    await db.refresh(user)

    logger.info(
        "Pengguna id=%s diperbarui oleh %s (role=%s aktif=%s)",
        user.id,
        actor.email,
        user.role,
        user.is_active,
    )

    return user
