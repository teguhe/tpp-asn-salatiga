"""Router Import Master Data bulanan (template & upload)."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_permission, require_roles
from app.core.database import get_db
from app.core.exceptions import BadRequestError
from app.models.user import User
from app.schemas.master_import import ImportRowError, ImportSummaryResponse
from app.services.audit import log_activity
from app.services.master_import import build_template, get_spec, read_rows, upsert_rows

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters", tags=["Import Master Data"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "masters.import.write"
TEMPLATE_DIR = Path(__file__).resolve().parents[3] / "templates"

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get(
    "/{module}/template",
    summary="Unduh template import master data (.xlsx)",
    response_class=FileResponse,
)
async def download_master_template(
    module: str,
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> FileResponse:
    spec = get_spec(module)
    path = TEMPLATE_DIR / spec.template_filename

    if not path.is_file():
        path = build_template(module, TEMPLATE_DIR)

    return FileResponse(path, filename=path.name, media_type=XLSX_MEDIA_TYPE)


@router.post(
    "/{module}/import",
    response_model=ImportSummaryResponse,
    summary="Import master data bulanan dari .xlsx",
)
async def import_master_data(
    module: str,
    request: Request,
    file: UploadFile = File(description="File template .xlsx."),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> ImportSummaryResponse:
    spec = get_spec(module)
    content = await file.read()

    if not content:
        raise BadRequestError("File import kosong.")

    rows, parse_errors = read_rows(module, content)
    created, updated = await upsert_rows(db, module=module, rows=rows, actor=user)

    await log_activity(
        db,
        user=user,
        action="IMPORT_MASTER",
        module=f"masters.{module}",
        details={
            "filename": file.filename,
            "created": created,
            "updated": updated,
            "skipped": len(parse_errors),
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return ImportSummaryResponse(
        module=module,
        label=spec.label,
        total_rows=len(rows) + len(parse_errors),
        created=created,
        updated=updated,
        skipped=len(parse_errors),
        errors=[
            ImportRowError(row=error.row, column=error.column, message=error.message)
            for error in parse_errors
        ],
    )
