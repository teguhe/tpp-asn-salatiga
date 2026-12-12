"""Router Master Besaran TPP bulanan (per OPD/unit/jabatan)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    ensure_period_within_max,
    get_client_ip,
    require_permission,
    require_roles,
)
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.tpp_besaran import (
    JenisJabatanLiteral,
    TppBesaranBulkRequest,
    TppBesaranBulkResponse,
    TppBesaranCreate,
    TppBesaranResponse,
    TppBesaranSummaryRow,
    TppBesaranUpdate,
)
from app.services.audit import log_activity
from app.services.tpp_besaran_service import (
    bulk_upsert,
    create_besaran,
    delete_besaran,
    list_besaran,
    summary_besaran,
    update_besaran,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters", tags=["Master Besaran TPP"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "masters.tpp_besaran.write"


@router.get(
    "/tpp-besaran",
    response_model=PaginatedResponse[TppBesaranResponse],
    summary="Daftar besaran TPP per periode",
)
async def read_tpp_besaran(
    periode: str = Query(description="Periode bulanan `YYYY-MM`."),
    jenis_jabatan: JenisJabatanLiteral | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[TppBesaranResponse]:
    await ensure_period_within_max(db, periode)

    items, total = await list_besaran(
        db,
        periode=periode,
        jenis_jabatan=jenis_jabatan,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[TppBesaranResponse](
        items=[TppBesaranResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/tpp-besaran/summary",
    response_model=list[TppBesaranSummaryRow],
    summary="Rekap nominal besaran TPP per jenis jabatan",
)
async def read_tpp_besaran_summary(
    periode: str = Query(description="Periode bulanan `YYYY-MM`."),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> list[TppBesaranSummaryRow]:
    await ensure_period_within_max(db, periode)

    return await summary_besaran(db, periode=periode)


@router.post(
    "/tpp-besaran",
    response_model=TppBesaranResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah besaran TPP",
)
async def create_tpp_besaran(
    payload: TppBesaranCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> TppBesaranResponse:
    await ensure_period_within_max(db, payload.periode)

    besaran = await create_besaran(db, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="CREATE_TPP_BESARAN",
        module="masters.tpp_besaran",
        target_id=besaran.id,
        details={
            "periode": besaran.periode,
            "kode_opd": besaran.kode_opd,
            "kode_unit": besaran.kode_unit,
            "kode_jabatan": besaran.kode_jabatan,
            "jenis_jabatan": besaran.jenis_jabatan,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(besaran)

    return TppBesaranResponse.model_validate(besaran)


@router.put(
    "/tpp-besaran/{besaran_id}",
    response_model=TppBesaranResponse,
    summary="Ubah besaran TPP",
)
async def update_tpp_besaran(
    besaran_id: int,
    payload: TppBesaranUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> TppBesaranResponse:
    besaran = await update_besaran(db, besaran_id=besaran_id, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="UPDATE_TPP_BESARAN",
        module="masters.tpp_besaran",
        target_id=besaran.id,
        details={
            "changes": {
                key: str(value) for key, value in payload.model_dump(exclude_unset=True).items()
            },
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(besaran)

    return TppBesaranResponse.model_validate(besaran)


@router.patch(
    "/tpp-besaran/bulk",
    response_model=TppBesaranBulkResponse,
    summary="Simpan massal besaran TPP (inline edit)",
)
async def bulk_save_tpp_besaran(
    payload: TppBesaranBulkRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> TppBesaranBulkResponse:
    for periode in {item.periode for item in payload.items}:
        await ensure_period_within_max(db, periode)

    models, created, updated = await bulk_upsert(db, items=payload.items, actor=user)

    await log_activity(
        db,
        user=user,
        action="BULK_UPSERT_TPP_BESARAN",
        module="masters.tpp_besaran",
        details={
            "created": created,
            "updated": updated,
            "periods": sorted({item.periode for item in payload.items}),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    for model in models:
        await db.refresh(model)

    return TppBesaranBulkResponse(
        created=created,
        updated=updated,
        items=[TppBesaranResponse.model_validate(model) for model in models],
    )


@router.delete(
    "/tpp-besaran/{besaran_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus besaran TPP",
)
async def delete_tpp_besaran(
    besaran_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> Response:
    besaran = await delete_besaran(db, besaran_id=besaran_id)

    await log_activity(
        db,
        user=user,
        action="DELETE_TPP_BESARAN",
        module="masters.tpp_besaran",
        target_id=besaran_id,
        details={
            "periode": besaran.periode,
            "kode_opd": besaran.kode_opd,
            "kode_unit": besaran.kode_unit,
            "kode_jabatan": besaran.kode_jabatan,
            "jenis_jabatan": besaran.jenis_jabatan,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
