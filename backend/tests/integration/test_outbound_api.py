"""Test integrasi Outbound REST API & API Key terhadap PostgreSQL nyata.

Membuktikan aturan `agents.md` §1.3:
- API hanya membaca `pencairan_approval_items` berstatus aktif (`APPROVED`).
- API key wajib aktif, belum kedaluwarsa, dan memiliki scope `pencairan:read`.
- Setiap akses dicatat ke `api_access_logs`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.models.api_key import ApiAccessLog
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.user import User
from app.schemas.pencairan import ApproveRequest
from app.services.api_key_service import (
    authenticate_api_key,
    create_api_key,
    log_api_access,
    revoke_api_key,
)
from app.services.pencairan_service import (
    approve_pencairan,
    external_items,
    external_summary,
    revoke_pencairan,
)
from sqlalchemy import func, select

pytestmark = pytest.mark.integration

PERIODE = "2026-12"
UNIT = "INTG-API"
NIP_1 = "198501012010011001"
NIP_2 = "199003152015032002"
SCOPE = "pencairan:read"


async def create_actor(db) -> User:
    actor = User(
        email="integration-outbound@salatiga.go.id",
        full_name="Integration Outbound",
        role="super_admin",
        unit_id=None,
        custom_permissions=[],
        is_active=True,
    )
    db.add(actor)
    await db.flush()

    return actor


async def create_approved_pengajuan(
    db,
    actor: User,
) -> tuple[PengajuanMaster, list[PengajuanDetail]]:
    master = PengajuanMaster(
        periode=PERIODE,
        unit_id=UNIT,
        batch_no=1,
        jenis_pengajuan="INDUK",
        status_lock=False,
        created_by=actor.id,
    )
    db.add(master)
    await db.flush()

    details: list[PengajuanDetail] = []

    for nip in (NIP_1, NIP_2):
        detail = PengajuanDetail(
            id_pengajuan=master.id,
            nip=nip,
            hari_kerja=20,
            hari_hadir=20,
            tpp_bruto_awal=Decimal("2000000.00"),
            tpp_diperhitungkan=Decimal("2000000.00"),
            pph21_tpp=Decimal("100000.00"),
            bpjs_ppu_1pct=Decimal("20000.00"),
            bpjs_apbd_4pct=Decimal("80000.00"),
            tpp_diterima=Decimal("1800000.00"),
            calc_snapshot={"mode": "TER"},
            calculated_at=datetime.now(UTC),
            created_by=actor.id,
        )
        db.add(detail)
        details.append(detail)

    await db.flush()

    return master, details


async def create_key(db, actor: User, *, scopes: list[str] | None = None, expires_in: int = 30):
    expires_at = datetime.now(UTC) + timedelta(days=expires_in)
    key, raw = await create_api_key(
        db,
        owner_email="mitra@sipd.go.id",
        label="Integrasi SIPD (uji)",
        scopes=scopes or [SCOPE],
        expires_at=expires_at,
        created_by=actor.id,
    )

    return key, raw


class TestApiKeyGuard:
    async def test_raw_tidak_dikenal_ditolak(self, db) -> None:
        with pytest.raises(UnauthorizedError):
            await authenticate_api_key(db, raw_key="eTPP_tidakvalid_123", required_scope=SCOPE)

    async def test_scope_kurang_ditolak(self, db) -> None:
        actor = await create_actor(db)
        _key, raw = await create_key(db, actor, scopes=["tpp:read"])

        with pytest.raises(ForbiddenError):
            await authenticate_api_key(db, raw_key=raw, required_scope=SCOPE)

    async def test_key_kedaluwarsa_ditolak(self, db) -> None:
        actor = await create_actor(db)
        _key, raw = await create_key(db, actor, expires_in=-1)

        with pytest.raises(UnauthorizedError, match="kedaluwarsa"):
            await authenticate_api_key(db, raw_key=raw, required_scope=SCOPE)

    async def test_key_dicabut_ditolak(self, db) -> None:
        actor = await create_actor(db)
        key, raw = await create_key(db, actor)

        await revoke_api_key(db, key_id=key.id, revoked_by=actor.id)

        with pytest.raises(UnauthorizedError, match="dinonaktifkan"):
            await authenticate_api_key(db, raw_key=raw, required_scope=SCOPE)


class TestOutboundHanyaApproved:
    async def test_summary_dan_items_hanya_data_approved(self, db) -> None:
        actor = await create_actor(db)
        master, details = await create_approved_pengajuan(db, actor)
        key, raw = await create_key(db, actor)

        summary_sebelum = await external_summary(db, periode=PERIODE, unit_id=UNIT)
        # Sebelum approve: belum ada data aktif yang boleh dibaca API.
        assert summary_sebelum.total_records == 0
        assert summary_sebelum.data == []

        approval, _items = await approve_pencairan(
            db,
            payload=ApproveRequest(
                id_pengajuan=master.id,
                detail_ids=[detail.id for detail in details],
                statement_accepted=True,
            ),
            actor=actor,
        )
        await authenticate_api_key(db, raw_key=raw, required_scope=SCOPE)

        summary = await external_summary(db, periode=PERIODE, unit_id=UNIT)
        assert summary.total_records == 2
        assert summary.total_diterima == Decimal("3600000.00")
        assert summary.data[0].unit_id == UNIT

        items = await external_items(db, periode=PERIODE, unit_id=UNIT)
        assert items.total_records == 2
        assert {item.nip for item in items.data} == {NIP_1, NIP_2}
        assert all(item.nomor_penetapan == approval.nomor_penetapan for item in items.data)
        assert items.data[0].rincian_kriteria

        # Revoke -> data langsung hilang dari Outbound API.
        await revoke_pencairan(
            db,
            approval_id=approval.id,
            reason="Uji integrasi isolasi Outbound API",
            actor=actor,
        )

        summary_setelah = await external_summary(db, periode=PERIODE, unit_id=UNIT)
        items_setelah = await external_items(db, periode=PERIODE, unit_id=UNIT)

        assert summary_setelah.total_records == 0
        assert items_setelah.total_records == 0


class TestApiAccessLogging:
    async def test_akses_api_tercatat(self, db) -> None:
        actor = await create_actor(db)
        key, _raw = await create_key(db, actor)

        before = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(ApiAccessLog)
                    .where(ApiAccessLog.api_key_id == key.id),
                )
            ).scalar_one(),
        )

        await log_api_access(
            db,
            api_key=key,
            method="GET",
            endpoint="/api/v1/external/pencairan/summary",
            query_params="periode=2026-12",
            status_code=200,
            ip_address="127.0.0.1",
            duration_ms=12,
        )
        await db.flush()

        after = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(ApiAccessLog)
                    .where(ApiAccessLog.api_key_id == key.id),
                )
            ).scalar_one(),
        )

        assert after == before + 1
