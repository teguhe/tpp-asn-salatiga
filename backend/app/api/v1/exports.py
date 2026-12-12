"""Router Export & Cetak: PDF F4 dan Excel."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.user import User
from app.services.export_service import (
    export_bank_xlsx,
    export_bruto_xlsx,
    export_bukti_penetapan,
    export_disiplin,
    export_lampiran_b,
    export_special_final,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Export & Cetak"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")


def _download(content: bytes | str, filename: str, media_type: str) -> Response:
    """Bungkus konten sebagai unduhan."""
    body = content.encode("utf-8") if isinstance(content, str) else content

    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/pengajuan/{master_id}/export/pdf",
    summary="Cetak Lampiran B.1–B.6 (PDF F4) atau pratinjau HTML",
)
async def export_pengajuan_lampiran(
    master_id: int,
    lampiran: str = Query(default="B1", pattern="^(B[1-6]|b[1-6])$"),
    export_format: str = Query(default="pdf", alias="format", pattern="^(pdf|html)$"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    content, filename, media_type = await export_lampiran_b(
        db,
        master_id=master_id,
        lampiran=lampiran.upper(),
        as_pdf=export_format == "pdf",
        actor=user,
    )

    return _download(content, filename, media_type)


@router.get(
    "/pengajuan/{master_id}/export/bank-xlsx",
    summary="Export Excel pemindahbukuan bank",
)
async def export_pengajuan_bank(
    master_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    content, filename, media_type = await export_bank_xlsx(db, master_id=master_id, actor=user)

    return _download(content, filename, media_type)


@router.get(
    "/pencairan/{approval_id}/bukti",
    summary="Cetak Bukti Penetapan Pencairan (PDF F4)",
)
async def export_pencairan_bukti(
    approval_id: int,
    export_format: str = Query(default="pdf", alias="format", pattern="^(pdf|html)$"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    content, filename, media_type = await export_bukti_penetapan(
        db,
        approval_id=approval_id,
        as_pdf=export_format == "pdf",
        actor=user,
    )

    return _download(content, filename, media_type)


@router.get(
    "/exports/bruto-xlsx",
    summary="Export Excel TPP Bruto per periode (global/OPD)",
)
async def export_bruto(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    content, filename, media_type = await export_bruto_xlsx(
        db,
        periode=periode,
        unit_id=unit_id,
        actor=user,
    )

    return _download(content, filename, media_type)


@router.get(
    "/exports/disiplin",
    summary="Export Disiplin Kinerja (.xlsx atau .pdf F4)",
)
async def export_disiplin_kinerja(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    export_format: str = Query(default="xlsx", alias="format", pattern="^(xlsx|pdf)$"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    content, filename, media_type = await export_disiplin(
        db,
        periode=periode,
        unit_id=unit_id,
        as_pdf=export_format == "pdf",
        actor=user,
    )

    return _download(content, filename, media_type)


@router.get(
    "/exports/special-final",
    summary="Cetak Lampiran C.1 — Master Khusus PPh 21 Final",
)
async def export_special_final_tpp(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str = Query(description="Kode OPD."),
    export_format: str = Query(default="pdf", alias="format", pattern="^(pdf|html)$"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> Response:
    content, filename, media_type = await export_special_final(
        db,
        periode=periode,
        unit_id=unit_id,
        as_pdf=export_format == "pdf",
        actor=user,
    )

    return _download(content, filename, media_type)
