"""Router PTKP Tahunan & Hard-Lock Coretax."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_permission, require_roles
from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.ptkp import (
    PtkpAddNewRequest,
    PtkpAnnualCreate,
    PtkpAnnualResponse,
    PtkpAnnualUpdate,
    PtkpImportError,
    PtkpImportResponse,
    PtkpLockRequest,
    PtkpLockResponse,
)
from app.services.audit import log_activity
from app.services.ptkp_service import (
    add_new_asn,
    create_row,
    delete_row,
    get_lock,
    list_ptkp,
    lock_ptkp,
    update_row,
    upsert_import_rows,
)
from app.services.xlsx_templates import (
    PTKP_TEMPLATE_FILENAME,
    generate_ptkp_template,
    read_ptkp_rows,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters/ptkp", tags=["PTKP Tahunan"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "masters.ptkp.write"
TEMPLATE_DIR = Path(__file__).resolve().parents[3] / "templates"


@router.get(
    "",
    response_model=PaginatedResponse[PtkpAnnualResponse],
    summary="Daftar PTKP tahunan",
)
async def read_ptkp_annual(
    tahun: int = Query(ge=2000, le=2100, description="Tahun PTKP."),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[PtkpAnnualResponse]:
    items, total = await list_ptkp(db, tahun=tahun, search=search, page=page, page_size=page_size)

    return PaginatedResponse[PtkpAnnualResponse](
        items=[PtkpAnnualResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/template",
    summary="Unduh template import PTKP (.xlsx)",
    response_class=FileResponse,
)
async def download_ptkp_template(
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> FileResponse:
    path = TEMPLATE_DIR / PTKP_TEMPLATE_FILENAME

    if not path.is_file():
        path = generate_ptkp_template(TEMPLATE_DIR)

    return FileResponse(
        path,
        filename=path.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.get(
    "/lock",
    response_model=PtkpLockResponse,
    summary="Status Hard-Lock PTKP tahunan",
)
async def read_ptkp_lock(
    tahun: int = Query(ge=2000, le=2100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PtkpLockResponse:
    lock = await get_lock(db, tahun)

    return PtkpLockResponse(
        tahun=tahun,
        is_locked=bool(lock and lock.is_locked),
        statement_accepted=bool(lock and lock.statement_accepted),
        locked_by=lock.locked_by if lock else None,
        locked_at=lock.locked_at if lock else None,
    )


@router.post(
    "/{tahun}/lock",
    response_model=PtkpLockResponse,
    summary="Kunci PTKP (Hard-Lock Coretax, wajib pernyataan)",
)
async def lock_ptkp_annual(
    tahun: int,
    payload: PtkpLockRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> PtkpLockResponse:
    lock = await lock_ptkp(db, tahun=tahun, actor=user)

    await log_activity(
        db,
        user=user,
        action="LOCK_PTKP",
        module="masters.ptkp",
        target_id=tahun,
        details={"statement_accepted": payload.statement_accepted},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(lock)

    return PtkpLockResponse(
        tahun=tahun,
        is_locked=lock.is_locked,
        statement_accepted=lock.statement_accepted,
        locked_by=lock.locked_by,
        locked_at=lock.locked_at,
    )


@router.post(
    "/{tahun}/add-new",
    response_model=PtkpAnnualResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah ASN baru (Insert-Only, diizinkan pasca-lock)",
)
async def add_new_ptkp_asn(
    tahun: int,
    payload: PtkpAddNewRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> PtkpAnnualResponse:
    row = await add_new_asn(db, tahun=tahun, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="INSERT_ONLY_PTKP",
        module="masters.ptkp",
        target_id=row.id,
        details={"tahun": tahun, "nip": row.nip, "ter_category": row.ter_category},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(row)

    return PtkpAnnualResponse.model_validate(row)


@router.post(
    "/import",
    response_model=PtkpImportResponse,
    summary="Import PTKP tahunan dari file .xlsx",
)
async def import_ptkp_annual(
    request: Request,
    tahun: int = Query(ge=2000, le=2100),
    file: UploadFile = File(description="File template PTKP (.xlsx)."),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> PtkpImportResponse:
    content = await file.read()

    if not content:
        raise BadRequestError("File import kosong.")

    try:
        rows, parse_errors = read_ptkp_rows(content)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    created, updated = await upsert_import_rows(db, tahun=tahun, rows=rows, actor=user)

    await log_activity(
        db,
        user=user,
        action="IMPORT_PTKP",
        module="masters.ptkp",
        target_id=tahun,
        details={
            "filename": file.filename,
            "created": created,
            "updated": updated,
            "skipped": len(parse_errors),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return PtkpImportResponse(
        tahun=tahun,
        total_rows=len(rows) + len(parse_errors),
        created=created,
        updated=updated,
        skipped=len(parse_errors),
        errors=[
            PtkpImportError(row=error.row, column=error.column, message=error.message)
            for error in parse_errors
        ],
    )


@router.post(
    "/{tahun}",
    response_model=PtkpAnnualResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah data PTKP (ditolak pasca-lock)",
)
async def create_ptkp_annual_row(
    tahun: int,
    payload: PtkpAnnualCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> PtkpAnnualResponse:
    row = await create_row(db, tahun=tahun, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="CREATE_PTKP",
        module="masters.ptkp",
        target_id=row.id,
        details={"tahun": tahun, "nip": row.nip},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(row)

    return PtkpAnnualResponse.model_validate(row)


@router.put(
    "/{row_id}",
    response_model=PtkpAnnualResponse,
    summary="Ubah data PTKP (ditolak pasca-lock)",
)
async def update_ptkp_annual_row(
    row_id: int,
    payload: PtkpAnnualUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> PtkpAnnualResponse:
    row = await update_row(db, row_id=row_id, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="UPDATE_PTKP",
        module="masters.ptkp",
        target_id=row.id,
        details={"changes": payload.model_dump(exclude_unset=True)},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(row)

    return PtkpAnnualResponse.model_validate(row)


@router.delete(
    "/{row_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus data PTKP (ditolak pasca-lock)",
)
async def delete_ptkp_annual_row(
    row_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> Response:
    row = await delete_row(db, row_id=row_id, actor=user)

    await log_activity(
        db,
        user=user,
        action="DELETE_PTKP",
        module="masters.ptkp",
        target_id=row_id,
        details={"tahun": row.tahun, "nip": row.nip},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
