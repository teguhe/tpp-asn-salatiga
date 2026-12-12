"""Test integrasi guard Periode Maksimal terhadap setting database nyata."""

from __future__ import annotations

import pytest
from app.api.deps import ensure_period_within_max
from app.core.exceptions import BadRequestError
from app.models.system import SystemSetting
from sqlalchemy import select

pytestmark = pytest.mark.integration


def next_period(periode: str) -> str:
    """Periode bulan berikutnya (`YYYY-MM`)."""
    year, month = (int(part) for part in periode.split("-"))

    if month >= 12:
        return f"{year + 1}-01"

    return f"{year}-{month + 1:02d}"


class TestPeriodGuard:
    async def test_max_period_dari_setting(self, db) -> None:
        max_period = (
            await db.execute(
                select(SystemSetting.value_text).where(SystemSetting.key == "max_period"),
            )
        ).scalar_one_or_none()

        if not max_period:
            pytest.skip("Database belum di-seed (system_settings.max_period tidak ada).")

        assert await ensure_period_within_max(db, max_period) == max_period

        with pytest.raises(BadRequestError):
            await ensure_period_within_max(db, next_period(max_period))

    async def test_format_periode_invalid(self, db) -> None:
        with pytest.raises(BadRequestError):
            await ensure_period_within_max(db, "2026-15")

        with pytest.raises(BadRequestError):
            await ensure_period_within_max(db, "2026/01")
