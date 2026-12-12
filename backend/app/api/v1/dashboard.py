"""Router Dashboard Summary & Monitoring."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.user import User
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    MonitoringBpjsRow,
    MonitoringPph21Row,
    MonitoringTppRow,
)
from app.services.dashboard_service import (
    dashboard_summary,
    monitoring_bpjs,
    monitoring_pph21,
    monitoring_tpp,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Dashboard & Monitoring"])

READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "admin_opd", "audit")


@router.get(
    "/dashboard/summary",
    response_model=DashboardSummaryResponse,
    summary="Ringkasan dashboard (Executive Context + KPI + progres OPD)",
)
async def read_dashboard_summary(
    periode: str = Query(description="Periode `YYYY-MM`."),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> DashboardSummaryResponse:
    return await dashboard_summary(db, periode=periode, actor=user)


@router.get(
    "/monitoring/tpp",
    response_model=list[MonitoringTppRow],
    summary="Monitoring TPP per OPD",
)
async def read_monitoring_tpp(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> list[MonitoringTppRow]:
    return await monitoring_tpp(db, periode=periode, unit_id=unit_id, actor=user)


@router.get(
    "/monitoring/pph21",
    response_model=list[MonitoringPph21Row],
    summary="Monitoring PPh 21 per OPD",
)
async def read_monitoring_pph21(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> list[MonitoringPph21Row]:
    return await monitoring_pph21(db, periode=periode, unit_id=unit_id, actor=user)


@router.get(
    "/monitoring/bpjs",
    response_model=list[MonitoringBpjsRow],
    summary="Monitoring BPJS Kesehatan per OPD",
)
async def read_monitoring_bpjs(
    periode: str = Query(description="Periode `YYYY-MM`."),
    unit_id: str | None = Query(default=None, max_length=50),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*READ_ROLES)),
) -> list[MonitoringBpjsRow]:
    return await monitoring_bpjs(db, periode=periode, unit_id=unit_id, actor=user)
