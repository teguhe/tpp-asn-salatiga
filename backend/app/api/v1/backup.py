"""Router Backup Terenkripsi, Restore, & Maintenance (Super Admin & Admin Utama)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.audit import (
    BackupCreatedResponse,
    BackupLogResponse,
    BackupRequest,
    RestoreRequest,
)
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.services.audit import log_activity
from app.services.backup import create_backup, list_backup_logs, restore_backup

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings", tags=["Backup & Restore"])

ADMIN_PANEL = ("super_admin", "admin_utama")


@router.post(
    "/backup",
    response_model=BackupCreatedResponse,
    summary="Buat backup database terenkripsi (AES-256-GCM)",
)
async def create_database_backup(
    payload: BackupRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> BackupCreatedResponse:
    result = await create_backup(db, created_by=user.id, label=payload.label)

    await log_activity(
        db,
        user=user,
        action="CREATE_BACKUP",
        module="backup",
        target_id=result["filename"],
        details={"size_bytes": result["size_bytes"], "checksum": result["checksum_sha256"]},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return BackupCreatedResponse(**result)


@router.get(
    "/backup/history",
    response_model=PaginatedResponse[BackupLogResponse],
    summary="Riwayat backup/restore",
)
async def read_backup_history(
    page: int = 1,
    page_size: int = 25,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> PaginatedResponse[BackupLogResponse]:
    items, total = await list_backup_logs(db, page=page, page_size=page_size)

    return PaginatedResponse[BackupLogResponse](
        items=[BackupLogResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.post(
    "/restore",
    summary="Restore database dari backup terenkripsi (DESTRUKTIF)",
)
async def restore_database(
    payload: RestoreRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> dict[str, str]:
    result = await restore_backup(db, filename=payload.filename, created_by=user.id)

    await log_activity(
        db,
        user=user,
        action="RESTORE_DATABASE",
        module="backup",
        target_id=payload.filename,
        details={"status": result["status"]},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    logger.warning("Database direstore dari %s oleh %s", payload.filename, user.email)

    return {"message": "Restore database berhasil.", "filename": payload.filename}
