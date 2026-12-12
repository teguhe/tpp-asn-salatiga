"""Router Audit Trail (Log Aktivitas Pengguna)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.audit import ActivityLog
from app.models.user import User
from app.schemas.audit import ActivityLogResponse
from app.schemas.common import PaginatedResponse, PaginationMeta

router = APIRouter(prefix="/audit", tags=["Audit Trail"])

AUDIT_READ_ROLES = ("super_admin", "admin_utama", "admin_kota", "audit")


@router.get(
    "/activity-logs",
    response_model=PaginatedResponse[ActivityLogResponse],
    summary="Telusuri log aktivitas pengguna",
)
async def read_activity_logs(
    page: int = 1,
    page_size: int = 25,
    module: str | None = None,
    action: str | None = None,
    user_email: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*AUDIT_READ_ROLES)),
) -> PaginatedResponse[ActivityLogResponse]:
    conditions = []

    if module:
        conditions.append(ActivityLog.module == module)

    if action:
        conditions.append(ActivityLog.action == action)

    if user_email:
        conditions.append(ActivityLog.user_email.ilike(f"%{user_email}%"))

    if date_from:
        conditions.append(ActivityLog.created_at >= date_from)

    if date_to:
        conditions.append(ActivityLog.created_at <= date_to)

    count_query = select(func.count()).select_from(ActivityLog)

    if conditions:
        count_query = count_query.where(*conditions)

    total = int((await db.execute(count_query)).scalar_one())

    query = (
        select(ActivityLog)
        .order_by(ActivityLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    if conditions:
        query = query.where(*conditions)

    items = list((await db.execute(query)).scalars().all())

    return PaginatedResponse[ActivityLogResponse](
        items=[ActivityLogResponse.model_validate(item) for item in items],
        meta=PaginationMeta.build(page=page, page_size=page_size, total=total),
    )
