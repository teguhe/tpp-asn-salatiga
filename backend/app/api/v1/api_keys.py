"""Router Manajemen API Key Outbound & Log Akses."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.api_key import (
    ApiAccessLogResponse,
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyResponse,
)
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.services.api_key_service import (
    create_api_key,
    list_access_logs,
    list_api_keys,
    revoke_api_key,
)
from app.services.audit import log_activity

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings/api-keys", tags=["API Key Outbound"])

MANAGE_ROLES = ("super_admin", "admin_utama")
READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "audit")


@router.get(
    "",
    response_model=PaginatedResponse[ApiKeyResponse],
    summary="Daftar API key Outbound",
)
async def read_api_keys(
    page: int = 1,
    page_size: int = 25,
    owner_email: str | None = None,
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[ApiKeyResponse]:
    items, total = await list_api_keys(
        db,
        page=page,
        page_size=page_size,
        owner_email=owner_email,
        is_active=is_active,
    )

    return PaginatedResponse[ApiKeyResponse](
        items=[ApiKeyResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/logs",
    response_model=PaginatedResponse[ApiAccessLogResponse],
    summary="Riwayat akses Outbound API",
)
async def read_api_access_logs(
    page: int = 1,
    page_size: int = 25,
    owner_email: str | None = None,
    endpoint: str | None = None,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[ApiAccessLogResponse]:
    items, total = await list_access_logs(
        db,
        page=page,
        page_size=page_size,
        owner_email=owner_email,
        endpoint=endpoint,
    )

    return PaginatedResponse[ApiAccessLogResponse](
        items=[ApiAccessLogResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.post(
    "",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Buat API key baru (plaintext hanya tampil sekali)",
)
async def create_new_api_key(
    payload: ApiKeyCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*MANAGE_ROLES)),
) -> ApiKeyCreatedResponse:
    api_key, raw_key = await create_api_key(
        db,
        owner_email=payload.owner_email,
        label=payload.label,
        scopes=list(payload.scopes),
        expires_at=payload.expires_at,
        created_by=user.id,
    )

    await log_activity(
        db,
        user=user,
        action="CREATE_API_KEY",
        module="api_keys",
        target_id=api_key.id,
        details={
            "owner_email": payload.owner_email,
            "label": payload.label,
            "scopes": list(payload.scopes),
            "expires_at": payload.expires_at.isoformat(),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(api_key)

    logger.warning("API key baru dibuat untuk %s oleh %s", payload.owner_email, user.email)

    return ApiKeyCreatedResponse(
        **ApiKeyResponse.model_validate(api_key).model_dump(),
        raw_key=raw_key,
    )


@router.post(
    "/{key_id}/revoke",
    response_model=ApiKeyResponse,
    summary="Revoke API key (Super Admin & Admin Utama)",
)
async def revoke_api_key_endpoint(
    key_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*MANAGE_ROLES)),
) -> ApiKeyResponse:
    api_key = await revoke_api_key(db, key_id=key_id, revoked_by=user.id)

    await log_activity(
        db,
        user=user,
        action="REVOKE_API_KEY",
        module="api_keys",
        target_id=key_id,
        details={"owner_email": api_key.owner_email},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(api_key)

    return ApiKeyResponse.model_validate(api_key)
