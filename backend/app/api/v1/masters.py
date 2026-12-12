"""Router Master Besaran TPP bulanan (per OPD/unit/jabatan)."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    ensure_period_within_max,
    get_client_ip,
    require_permission,
    require_roles,
)
from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.master_import import ImportRowError, ImportSummaryResponse
from app.schemas.tpp_besaran import (
    JenisJabatanLiteral,
    MasterUnitListResponse,
    MasterUnitResponse,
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
    import_rows,
    list_besaran,
    list_units,
    summary_besaran,
    update_besaran,
)
from app.services.xlsx_besaran import (
    TEMPLATE_FILENAMES,
    generate_besaran_template,
    read_besaran_rows,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters", tags=["Master Besaran TPP"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "masters.tpp_besaran.write"
TEMPLATE_DIR = Path(__file__).resolve().parents[3] / "templates"
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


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
            "induk_id": besaran.induk_id,
            "unit_id": besaran.unit_id,
            "jabatan_id": besaran.jabatan_id,
            "jenis_jabatan": besaran.jenis_jabatan,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(besaran)

    return TppBesaranResponse.model_validate(besaran)


@router.get(
    "/units",
    response_model=MasterUnitListResponse,
    summary="Daftar unit kerja (hierarki induk → unit) untuk form besaran",
)
async def read_master_units(
    induk_id: str | None = Query(default=None, max_length=50),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=1000, ge=1, le=2000),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> MasterUnitListResponse:
    items, total = await list_units(
        db,
        induk_id=induk_id,
        search=search,
        limit=limit,
    )

    return MasterUnitListResponse(
        items=[MasterUnitResponse.model_validate(item) for item in items],
        total=total,
    )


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


@router.get(
    "/tpp-besaran/template",
    summary="Unduh template import Besaran TPP per jenis jabatan (.xlsx)",
    response_class=FileResponse,
)
async def download_tpp_besaran_template(
    jenis: JenisJabatanLiteral = Query(default="STRUKTURAL"),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> FileResponse:
    path = TEMPLATE_DIR / TEMPLATE_FILENAMES[jenis]

    if not path.is_file():
        path = generate_besaran_template(TEMPLATE_DIR, jenis)

    return FileResponse(path, filename=path.name, media_type=XLSX_MEDIA_TYPE)


@router.post(
    "/tpp-besaran/import",
    response_model=ImportSummaryResponse,
    summary="Import massal Besaran TPP per jenis jabatan (.xlsx/.csv, upsert)",
)
async def import_tpp_besaran(
    request: Request,
    file: UploadFile = File(description="File template Besaran TPP (.xlsx/.csv)."),
    jenis: JenisJabatanLiteral = Query(default="STRUKTURAL"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> ImportSummaryResponse:
    content = await file.read()

    if not content:
        raise BadRequestError("File import kosong.")

    rows, parse_errors = read_besaran_rows(
        content,
        jenis_jabatan=jenis,
        filename=file.filename,
    )

    for periode in {str(row["periode"]) for row in rows}:
        await ensure_period_within_max(db, periode)

    created, updated, units_synced = await import_rows(db, rows=rows, actor=user)

    await log_activity(
        db,
        user=user,
        action="IMPORT_TPP_BESARAN",
        module="masters.tpp_besaran",
        details={
            "filename": file.filename,
            "jenis_jabatan": jenis,
            "created": created,
            "updated": updated,
            "units_synced": units_synced,
            "skipped": len(parse_errors),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return ImportSummaryResponse(
        module="tpp-besaran",
        label=f"Besaran TPP {jenis}",
        total_rows=len(rows) + len(parse_errors),
        created=created,
        updated=updated,
        skipped=len(parse_errors),
        errors=[
            ImportRowError(row=error.row, column=error.column, message=error.message)
            for error in parse_errors
        ],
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
            "induk_id": besaran.induk_id,
            "unit_id": besaran.unit_id,
            "jabatan_id": besaran.jabatan_id,
            "jenis_jabatan": besaran.jenis_jabatan,
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
