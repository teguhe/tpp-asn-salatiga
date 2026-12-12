"""Service manajemen API Key Outbound & pencatatan log akses."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import generate_api_key, hash_api_key
from app.models.api_key import ApiAccessLog, ApiKey

logger = logging.getLogger(__name__)


async def create_api_key(
    db: AsyncSession,
    *,
    owner_email: str,
    label: str,
    scopes: list[str],
    expires_at: datetime,
    created_by: int | None,
) -> tuple[ApiKey, str]:
    """Buat API key baru.

    Returns:
        Tuple `(model, raw_key)` — `raw_key` hanya dikembalikan sekali.
    """
    generated = generate_api_key()

    api_key = ApiKey(
        owner_email=owner_email,
        label=label,
        key_prefix=generated.prefix,
        key_hash=generated.hash,
        scopes=scopes,
        expires_at=expires_at,
        is_active=True,
        created_by=created_by,
    )

    db.add(api_key)
    await db.flush()

    return api_key, generated.raw


async def list_api_keys(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 25,
    owner_email: str | None = None,
    is_active: bool | None = None,
) -> tuple[list[ApiKey], int]:
    """Daftar API key dengan filter & paginasi."""
    conditions = []

    if owner_email:
        conditions.append(ApiKey.owner_email.ilike(f"%{owner_email}%"))

    if is_active is not None:
        conditions.append(ApiKey.is_active.is_(is_active))

    count_query = select(func.count()).select_from(ApiKey)

    if conditions:
        count_query = count_query.where(*conditions)

    total = int((await db.execute(count_query)).scalar_one())

    query = select(ApiKey).order_by(ApiKey.created_at.desc()).offset((page - 1) * page_size).limit(
        page_size,
    )

    if conditions:
        query = query.where(*conditions)

    items = list((await db.execute(query)).scalars().all())

    return items, total


async def revoke_api_key(
    db: AsyncSession,
    *,
    key_id: int,
    revoked_by: int | None,
) -> ApiKey:
    """Nonaktifkan API key (revoke)."""
    api_key = await db.get(ApiKey, key_id)

    if api_key is None:
        raise NotFoundError("API key tidak ditemukan.")

    if not api_key.is_active:
        raise UnauthorizedError("API key sudah tidak aktif.")

    api_key.is_active = False

    await db.flush()
    logger.info("API key id=%s di-revoke oleh user=%s", key_id, revoked_by)

    return api_key


async def authenticate_api_key(
    db: AsyncSession,
    *,
    raw_key: str,
    required_scope: str,
) -> ApiKey:
    """Validasi header `X-API-Key` (hash, aktif, belum kedaluwarsa, scope)."""
    if not raw_key or not raw_key.strip():
        raise UnauthorizedError("Header X-API-Key wajib diisi.")

    key_hash = hash_api_key(raw_key.strip())
    result = await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
    api_key = result.scalar_one_or_none()

    if api_key is None:
        raise UnauthorizedError("API key tidak dikenal.")

    if not api_key.is_active:
        raise UnauthorizedError("API key sudah dinonaktifkan.")

    expires_at = api_key.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if expires_at <= datetime.now(UTC):
        raise UnauthorizedError("API key telah kedaluwarsa.")

    scopes: Any = api_key.scopes or []

    if isinstance(scopes, dict):
        scopes = [scope for scope, allowed in scopes.items() if allowed]

    if required_scope not in scopes:
        raise ForbiddenError(f"API key tidak memiliki scope '{required_scope}'.")

    return api_key


async def log_api_access(
    db: AsyncSession,
    *,
    api_key: ApiKey | None,
    method: str,
    endpoint: str,
    query_params: str | None = None,
    status_code: int | None = None,
    ip_address: str | None = None,
    duration_ms: int | None = None,
) -> None:
    """Catat satu pemanggilan Outbound API (tanpa commit)."""
    db.add(
        ApiAccessLog(
            api_key_id=api_key.id if api_key else None,
            owner_email=api_key.owner_email if api_key else None,
            method=method[:10],
            endpoint=endpoint[:255],
            query_params=query_params,
            status_code=status_code,
            ip_address=ip_address,
            duration_ms=duration_ms,
            created_at=datetime.now(UTC),
        ),
    )


async def list_access_logs(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 25,
    owner_email: str | None = None,
    endpoint: str | None = None,
) -> tuple[list[ApiAccessLog], int]:
    """Daftar log akses Outbound API dengan paginasi."""
    conditions = []

    if owner_email:
        conditions.append(ApiAccessLog.owner_email.ilike(f"%{owner_email}%"))

    if endpoint:
        conditions.append(ApiAccessLog.endpoint.ilike(f"%{endpoint}%"))

    count_query = select(func.count()).select_from(ApiAccessLog)

    if conditions:
        count_query = count_query.where(*conditions)

    total = int((await db.execute(count_query)).scalar_one())

    query = (
        select(ApiAccessLog)
        .order_by(ApiAccessLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    if conditions:
        query = query.where(*conditions)

    items = list((await db.execute(query)).scalars().all())

    return items, total
