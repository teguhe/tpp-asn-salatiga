"""Outbound REST API — data pencairan resmi (X-API-Key).

WAJIB hanya membaca `pencairan_approval_items` dengan
`is_active_approved = TRUE` (dilarang membaca draft `pengajuan_detail`).
Setiap pemanggilan dicatat ke `api_access_logs`.
"""

from __future__ import annotations

import logging
import time

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_api_key
from app.core.database import get_db
from app.models.api_key import ApiKey
from app.schemas.pencairan import (
    ExternalPencairanItemsResponse,
    ExternalPencairanSummaryResponse,
)
from app.services.api_key_service import log_api_access
from app.services.pencairan_service import external_items, external_summary

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/external/pencairan", tags=["Outbound API Pencairan"])

REQUIRED_SCOPE = "pencairan:read"


@router.get(
    "/summary",
    response_model=ExternalPencairanSummaryResponse,
    summary="Rekap pencairan resmi per OPD & jenis ASN",
)
async def read_external_summary(
    request: Request,
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key(REQUIRED_SCOPE)),
) -> ExternalPencairanSummaryResponse:
    started = time.perf_counter()
    result = await external_summary(db, periode=periode, unit_id=unit_id)
    duration_ms = int((time.perf_counter() - started) * 1000)

    await log_api_access(
        db,
        api_key=api_key,
        method="GET",
        endpoint=str(request.url.path),
        query_params=str(request.query_params),
        status_code=200,
        ip_address=get_client_ip(request),
        duration_ms=duration_ms,
    )
    await db.commit()

    return result


@router.get(
    "/items",
    response_model=ExternalPencairanItemsResponse,
    summary="Rincian ASN yang telah ditetapkan cair (snapshot immutable)",
)
async def read_external_items(
    request: Request,
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    nip: str | None = Query(default=None, max_length=30),
    db: AsyncSession = Depends(get_db),
    api_key: ApiKey = Depends(require_api_key(REQUIRED_SCOPE)),
) -> ExternalPencairanItemsResponse:
    started = time.perf_counter()
    result = await external_items(db, periode=periode, unit_id=unit_id, nip=nip)
    duration_ms = int((time.perf_counter() - started) * 1000)

    await log_api_access(
        db,
        api_key=api_key,
        method="GET",
        endpoint=str(request.url.path),
        query_params=str(request.query_params),
        status_code=200,
        ip_address=get_client_ip(request),
        duration_ms=duration_ms,
    )
    await db.commit()

    return result
