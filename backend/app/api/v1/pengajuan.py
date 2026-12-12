"""Router Pengajuan TPP: Generate, Lock/Unlock, Input Detail, Proses Hitung."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_permission, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.pengajuan import (
    CalculateRequest,
    CalculateResponse,
    DetailBulkUpdateRequest,
    DetailBulkUpdateResponse,
    GenerateRequest,
    GenerateResponse,
    LockRequest,
    PengajuanDetailPage,
    PengajuanMasterResponse,
)
from app.services.audit import log_activity
from app.services.pengajuan_service import (
    calculate_pengajuan,
    generate_pengajuan,
    get_pengajuan_detail_page,
    list_pengajuan,
    toggle_lock,
    update_details,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pengajuan", tags=["Pengajuan TPP"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "pengajuan.write"


@router.post(
    "/generate",
    response_model=GenerateResponse,
    summary="Generate data pengajuan TPP (multi-batch)",
)
async def generate(
    payload: GenerateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> GenerateResponse:
    result = await generate_pengajuan(db, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="GENERATE_PENGAJUAN",
        module="pengajuan",
        target_id=result.id,
        details={
            "periode": result.periode,
            "unit_id": result.unit_id,
            "batch_no": result.batch_no,
            "jenis_pengajuan": result.jenis_pengajuan,
            "jumlah_detail": result.jumlah_detail,
            "jumlah_dikecualikan": result.jumlah_dikecualikan,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return result


@router.get(
    "",
    response_model=PaginatedResponse[PengajuanMasterResponse],
    summary="Daftar pengajuan TPP",
)
async def read_pengajuan(
    periode: str | None = Query(default=None, max_length=7),
    unit_id: str | None = Query(default=None, max_length=50),
    status_lock: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[PengajuanMasterResponse]:
    items, total = await list_pengajuan(
        db,
        periode=periode,
        unit_id=unit_id,
        status_lock=status_lock,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[PengajuanMasterResponse](
        items=items,
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/{master_id}",
    response_model=PengajuanMasterResponse,
    summary="Detail ringkas pengajuan",
)
async def read_pengajuan_master(
    master_id: int,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PengajuanMasterResponse:
    master, _items, _total = await get_pengajuan_detail_page(
        db,
        master_id=master_id,
        page=1,
        page_size=1,
    )

    return master


@router.get(
    "/{master_id}/details",
    response_model=PengajuanDetailPage,
    summary="Halaman detail pengajuan (paginasi server-side)",
)
async def read_pengajuan_details(
    master_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None, max_length=100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PengajuanDetailPage:
    master, items, total = await get_pengajuan_detail_page(
        db,
        master_id=master_id,
        page=page,
        page_size=page_size,
        search=search,
    )

    return PengajuanDetailPage(
        master=master,
        items=items,
        page=page,
        page_size=page_size,
        total=total,
    )


@router.patch(
    "/{master_id}/lock",
    response_model=PengajuanMasterResponse,
    summary="Kunci/buka kunci pengajuan (trigger notifikasi Telegram)",
)
async def lock_pengajuan(
    master_id: int,
    payload: LockRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> PengajuanMasterResponse:
    await toggle_lock(
        db,
        master_id=master_id,
        status_lock=payload.status_lock,
        reason=payload.reason,
        actor=user,
    )

    await log_activity(
        db,
        user=user,
        action="LOCK_PENGAJUAN" if payload.status_lock else "UNLOCK_PENGAJUAN",
        module="pengajuan",
        target_id=master_id,
        details={"status_lock": payload.status_lock, "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    refreshed, _items, _total = await get_pengajuan_detail_page(
        db,
        master_id=master_id,
        page=1,
        page_size=1,
    )

    return refreshed


@router.put(
    "/{master_id}/details",
    response_model=DetailBulkUpdateResponse,
    summary="Simpan input detail OPD (inline edit)",
)
async def save_pengajuan_details(
    master_id: int,
    payload: DetailBulkUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> DetailBulkUpdateResponse:
    updated = await update_details(db, master_id=master_id, items=payload.items, actor=user)

    await log_activity(
        db,
        user=user,
        action="UPDATE_PENGAJUAN_DETAILS",
        module="pengajuan",
        target_id=master_id,
        details={"updated": updated},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return DetailBulkUpdateResponse(updated=updated, total=updated)


@router.post(
    "/{master_id}/calculate",
    response_model=CalculateResponse,
    summary="Proses Hitung (Calculation Engine) seluruh baris",
)
async def calculate(
    master_id: int,
    payload: CalculateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> CalculateResponse:
    result = await calculate_pengajuan(
        db,
        master_id=master_id,
        actor=user,
        force_unclosed_prior_periods=payload.force_unclosed_prior_periods,
    )

    await log_activity(
        db,
        user=user,
        action="CALCULATE_PENGAJUAN",
        module="pengajuan",
        target_id=master_id,
        details={
            "processed": result.processed,
            "total_bruto": str(result.total_bruto),
            "total_pph21": str(result.total_pph21),
            "force_unclosed_prior_periods": payload.force_unclosed_prior_periods,
            "prior_period_warnings": result.prior_period_warnings,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return result
