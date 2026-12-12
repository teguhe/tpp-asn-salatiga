"""Router Penetapan Pencairan TPP (internal)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_permission, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.pencairan import (
    ApproveRequest,
    ApproveResponse,
    PencairanApprovalDetailResponse,
    PencairanApprovalResponse,
    PencairanHistoryOption,
    RevokeRequest,
)
from app.services.audit import log_activity
from app.services.pencairan_service import (
    approve_pencairan,
    approved_nips,
    get_approval_detail,
    history_options,
    list_approvals,
    revoke_pencairan,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pencairan", tags=["Penetapan Pencairan TPP"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "pencairan.write"
REVOKE_ROLES = ("super_admin", "admin_utama")


@router.get(
    "/history-options",
    response_model=list[PencairanHistoryOption],
    summary="Tahap 1 — pilih riwayat pengajuan yang sudah dihitung",
)
async def read_history_options(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str = Query(description="Kode OPD."),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> list[PencairanHistoryOption]:
    return await history_options(db, periode=periode, unit_id=unit_id, actor=user)


@router.get(
    "/approved-nips",
    response_model=list[str],
    summary="Daftar NIP yang sudah ditetapkan cair (aktif) pada periode/OPD",
)
async def read_approved_nips(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> list[str]:
    return await approved_nips(db, periode=periode, unit_id=unit_id)


@router.post(
    "/approve",
    response_model=ApproveResponse,
    summary="Tahap 2 — tetapkan pencairan (Select All/Partial)",
)
async def approve(
    payload: ApproveRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> ApproveResponse:
    approval, items = await approve_pencairan(db, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="APPROVE_PENCAIRAN",
        module="pencairan",
        target_id=approval.id,
        details={
            "nomor_penetapan": approval.nomor_penetapan,
            "periode": approval.periode,
            "unit_id": approval.unit_id,
            "total_pegawai": approval.total_pegawai,
            "total_bruto": str(approval.total_bruto),
            "total_diterima": str(approval.total_diterima),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(approval)

    detail = await get_approval_detail(db, approval_id=approval.id)

    return ApproveResponse(
        approval=detail,
        message=(
            f"Penetapan pencairan {approval.nomor_penetapan} berhasil "
            f"({len(items)} ASN)."
        ),
    )


@router.get(
    "/approvals",
    response_model=PaginatedResponse[PencairanApprovalResponse],
    summary="Riwayat penetapan pencairan",
)
async def read_approvals(
    periode: str | None = Query(default=None, max_length=7),
    unit_id: str | None = Query(default=None, max_length=50),
    status: str | None = Query(default=None, pattern="^(APPROVED|REVOKED)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[PencairanApprovalResponse]:
    items, total = await list_approvals(
        db,
        periode=periode,
        unit_id=unit_id,
        status=status,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[PencairanApprovalResponse](
        items=[PencairanApprovalResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/approvals/{approval_id}",
    response_model=PencairanApprovalDetailResponse,
    summary="Detail penetapan (snapshot item)",
)
async def read_approval_detail(
    approval_id: int,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PencairanApprovalDetailResponse:
    return await get_approval_detail(db, approval_id=approval_id)


@router.post(
    "/{approval_id}/revoke",
    response_model=PencairanApprovalResponse,
    summary="Batalkan penetapan pencairan (Super Admin/Admin Utama)",
)
async def revoke(
    approval_id: int,
    payload: RevokeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*REVOKE_ROLES)),
) -> PencairanApprovalResponse:
    approval = await revoke_pencairan(
        db,
        approval_id=approval_id,
        reason=payload.reason,
        actor=user,
    )

    await log_activity(
        db,
        user=user,
        action="REVOKE_PENCAIRAN",
        module="pencairan",
        target_id=approval.id,
        details={
            "nomor_penetapan": approval.nomor_penetapan,
            "periode": approval.periode,
            "unit_id": approval.unit_id,
            "reason": payload.reason,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(approval)

    return PencairanApprovalResponse.model_validate(approval)
