"""Activity Logger (Audit Trail) — append-only ke tabel `activity_logs`."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import ActivityLog
from app.models.user import User

logger = logging.getLogger(__name__)


async def log_activity(
    db: AsyncSession,
    *,
    user: User | None,
    action: str,
    module: str,
    target_id: str | int | None = None,
    details: Any | None = None,
    ip_address: str | None = None,
    commit: bool = False,
) -> ActivityLog:
    """Catat satu aktivitas krusial.

    Args:
        db: Sesi database aktif (transaksi mengikuti pemanggil).
        user: Pengguna yang melakukan aksi (None untuk aksi sistem).
        action: Aksi, mis. `UPDATE_MAX_PERIOD`, `REVOKE_API_KEY`.
        module: Modul, mis. `settings`, `pencairan`.
        target_id: ID entitas terdampak (opsional).
        details: Payload JSON tambahan (opsional).
        ip_address: IP pemanggil (opsional).
        commit: Jika True, commit transaksi setelah menulis log.
    """
    entry = ActivityLog(
        user_id=user.id if user else None,
        user_email=user.email if user else "system@e-tpp",
        role=user.role if user else "system",
        action=action,
        module=module,
        target_id=str(target_id) if target_id is not None else None,
        details=details,
        ip_address=ip_address,
        created_at=datetime.now(UTC),
    )

    db.add(entry)

    if commit:
        await db.commit()
        await db.refresh(entry)

    logger.info(
        "AUDIT module=%s action=%s user=%s target=%s",
        module,
        action,
        entry.user_email,
        entry.target_id,
    )

    return entry
