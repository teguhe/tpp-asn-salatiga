"""Router Master Penerima TPP (sinkronisasi Pull API eksternal)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import ensure_period_within_max, get_client_ip, require_permission, require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.external import (
    RecipientResponse,
    RecipientSyncRequest,
    RecipientSyncResponse,
)
from app.services.audit import log_activity
from app.services.external_tpp_api import get_external_tpp_api_client
from app.services.recipient_service import list_recipients, upsert_recipients

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/masters/recipients", tags=["Master Penerima TPP"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")
WRITE_PERMISSION = "masters.recipients.write"


@router.get(
    "",
    response_model=PaginatedResponse[RecipientResponse],
    summary="Daftar penerima TPP per periode",
)
async def read_recipients(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*READ_ROLES)),
) -> PaginatedResponse[RecipientResponse]:
    await ensure_period_within_max(db, periode)

    items, total = await list_recipients(
        db,
        periode=periode,
        unit_id=unit_id,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse[RecipientResponse](
        items=[RecipientResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )


@router.post(
    "/sync-api",
    response_model=RecipientSyncResponse,
    summary="Tarik & sinkronkan penerima TPP dari API eksternal",
)
async def sync_recipients(
    payload: RecipientSyncRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permission(WRITE_PERMISSION)),
) -> RecipientSyncResponse:
    await ensure_period_within_max(db, payload.periode)

    client = get_external_tpp_api_client()
    records = await client.fetch_recipients(periode=payload.periode, unit_id=payload.unit_id)
    created, updated = await upsert_recipients(db, periode=payload.periode, records=records)

    await log_activity(
        db,
        user=user,
        action="SYNC_TPP_RECIPIENTS",
        module="masters.recipients",
        details={
            "periode": payload.periode,
            "unit_id": payload.unit_id,
            "fetched": len(records),
            "created": created,
            "updated": updated,
            "mode": "mock" if client.is_mock else "live",
        },
        ip_address=get_client_ip(request),
    )
    await db.commit()

    logger.info(
        "Sinkronisasi penerima TPP periode=%s oleh %s (%s baru, %s update)",
        payload.periode,
        user.email,
        created,
        updated,
    )

    return RecipientSyncResponse(
        periode=payload.periode,
        unit_id=payload.unit_id,
        fetched=len(records),
        created=created,
        updated=updated,
        mode="mock" if client.is_mock else "live",
    )
