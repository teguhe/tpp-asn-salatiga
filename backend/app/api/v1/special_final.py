"""Router Master Khusus PPh 21 Final (Plt/Plh/Pj, Tubel, Penugasan)."""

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
from app.schemas.special_final import (
    SpecialFinalCalculateRequest,
    SpecialFinalCalculateResponse,
    SpecialFinalCreate,
    SpecialFinalImportResponse,
    SpecialFinalResponse,
    SpecialFinalUpdate,
)
from app.services.audit import log_activity
from app.services.pengajuan_service import ensure_unit_access
from app.services.special_final_service import (
    calculate_period,
    create_special_final,
    delete_special_final,
    list_special_final,
    update_special_final,
    upsert_import_rows,
)
from app.services.xlsx_templates import (
    SPECIAL_FINAL_TEMPLATE_FILENAME,
    generate_special_final_template,
    read_special_final_rows,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters/special-final-tpp", tags=["Master Khusus PPh Final"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "masters.special_final.write"
TEMPLATE_DIR = Path(__file__).resolve().parents[3] / "templates"


@router.get(
    "",
    response_model=PaginatedResponse[SpecialFinalResponse],
    summary="Daftar Master Khusus PPh 21 Final",
)
async def read_special_final(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    kategori: str | None = Query(default=None, max_length=30),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[SpecialFinalResponse]:
    scoped_unit = user.unit_id if user.role == "admin_opd" else unit_id

    if unit_id:
        ensure_unit_access(user, unit_id)

    items, total = await list_special_final(
        db,
        periode=periode,
        unit_id=scoped_unit,
        kategori=kategori,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[SpecialFinalResponse](
        items=[SpecialFinalResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.get(
    "/template",
    summary="Unduh template import PPh Final (.xlsx)",
    response_class=FileResponse,
)
async def download_special_final_template(
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> FileResponse:
    path = TEMPLATE_DIR / SPECIAL_FINAL_TEMPLATE_FILENAME

    if not path.is_file():
        path = generate_special_final_template(TEMPLATE_DIR)

    return FileResponse(
        path,
        filename=path.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.post(
    "/import",
    response_model=SpecialFinalImportResponse,
    summary="Import massal PPh Final dari .xlsx",
)
async def import_special_final(
    request: Request,
    file: UploadFile = File(description="File template PPh Final (.xlsx)."),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> SpecialFinalImportResponse:
    content = await file.read()

    if not content:
        raise BadRequestError("File import kosong.")

    rows, parse_errors = read_special_final_rows(content)
    created, updated = await upsert_import_rows(db, rows=rows, actor=user)

    await log_activity(
        db,
        user=user,
        action="IMPORT_SPECIAL_FINAL",
        module="masters.special_final",
        details={
            "filename": file.filename,
            "created": created,
            "updated": updated,
            "skipped": len(parse_errors),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return SpecialFinalImportResponse(
        total_rows=len(rows) + len(parse_errors),
        created=created,
        updated=updated,
        skipped=len(parse_errors),
        errors=[
            {"row": error.row, "column": error.column, "message": error.message}
            for error in parse_errors
        ],
    )


@router.post(
    "/calculate",
    response_model=SpecialFinalCalculateResponse,
    summary="Hitung otomatis PPh Final satu periode/OPD",
)
async def calculate_special_final(
    payload: SpecialFinalCalculateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> SpecialFinalCalculateResponse:
    result = await calculate_period(
        db,
        periode=payload.periode,
        unit_id=payload.unit_id,
        actor=user,
    )

    await log_activity(
        db,
        user=user,
        action="CALCULATE_SPECIAL_FINAL",
        module="masters.special_final",
        target_id=payload.unit_id,
        details={
            "periode": payload.periode,
            "processed": result.processed,
            "total_pph21_final": str(result.total_pph21_final),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return result


@router.post(
    "",
    response_model=SpecialFinalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah baris PPh Final",
)
async def create_special_final_row(
    payload: SpecialFinalCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> SpecialFinalResponse:
    row = await create_special_final(db, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="CREATE_SPECIAL_FINAL",
        module="masters.special_final",
        target_id=row.id,
        details={"nip": row.nip, "kategori": row.kategori, "periode": row.periode},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(row)

    return SpecialFinalResponse.model_validate(row)


@router.put(
    "/{row_id}",
    response_model=SpecialFinalResponse,
    summary="Ubah baris PPh Final (hitung ulang)",
)
async def update_special_final_row(
    row_id: int,
    payload: SpecialFinalUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> SpecialFinalResponse:
    row = await update_special_final(db, row_id=row_id, payload=payload, actor=user)

    await log_activity(
        db,
        user=user,
        action="UPDATE_SPECIAL_FINAL",
        module="masters.special_final",
        target_id=row.id,
        details={"changes": payload.model_dump(exclude_unset=True)},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(row)

    return SpecialFinalResponse.model_validate(row)


@router.delete(
    "/{row_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hapus baris PPh Final",
)
async def delete_special_final_row(
    row_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> Response:
    row = await delete_special_final(db, row_id=row_id, actor=user)

    await log_activity(
        db,
        user=user,
        action="DELETE_SPECIAL_FINAL",
        module="masters.special_final",
        target_id=row_id,
        details={"nip": row.nip, "kategori": row.kategori, "periode": row.periode},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
