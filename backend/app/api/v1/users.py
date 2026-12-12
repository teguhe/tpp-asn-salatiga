"""Router Master Pengguna (Super Admin & Admin Utama)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import UserResponse, UserUpdateRequest
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.services.audit import log_activity
from app.services.user_service import get_user_or_404, list_users, update_user

router = APIRouter(prefix="/settings/users", tags=["Master Pengguna"])

ADMIN_PANEL = ("super_admin", "admin_utama")


@router.get(
    "",
    response_model=PaginatedResponse[UserResponse],
    summary="Daftar pengguna (Super Admin & Admin Utama)",
)
async def read_users(
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    unit_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> PaginatedResponse[UserResponse]:
    items, total = await list_users(
        db,
        page=page,
        page_size=page_size,
        search=search,
        role=role,
        is_active=is_active,
        unit_id=unit_id,
    )

    return PaginatedResponse[UserResponse](
        items=[UserResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Detail pengguna",
)
async def read_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> UserResponse:
    return UserResponse.model_validate(await get_user_or_404(db, user_id))


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Ubah role/unit/permission/status pengguna",
)
async def update_user_account(
    user_id: int,
    payload: UserUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(require_roles(*ADMIN_PANEL)),
) -> UserResponse:
    updated = await update_user(db, user_id=user_id, payload=payload, actor=actor)

    await log_activity(
        db,
        user=actor,
        action="UPDATE_USER",
        module="users",
        target_id=user_id,
        details=payload.model_dump(exclude_unset=True, exclude_none=True),
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return UserResponse.model_validate(updated)
