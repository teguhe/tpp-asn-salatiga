"""Test integrasi Penetapan Pencairan terhadap PostgreSQL nyata.

Skenario: approve (snapshot immutable + auto-lock) → anti double-approve →
revoke (tarik dari Outbound API) → re-approve setelah revoke.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from app.core.exceptions import BadRequestError, ConflictError
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.user import User
from app.schemas.pencairan import ApproveRequest
from app.services.pencairan_service import (
    approve_pencairan,
    approved_nips,
    revoke_pencairan,
)

pytestmark = pytest.mark.integration

PERIODE = "2026-12"
UNIT = "INTG-OPD"
NIP_1 = "198501012010011001"
NIP_2 = "199003152015032002"


async def create_actor(db) -> User:
    actor = User(
        email="integration-test@salatiga.go.id",
        full_name="Integration Tester",
        role="super_admin",
        unit_id=None,
        custom_permissions=[],
        is_active=True,
    )
    db.add(actor)
    await db.flush()

    return actor


async def create_pengajuan(db, actor: User, *, calculated: bool = True):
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
            persentase_kehadiran=Decimal("100.00"),
            tpp_bruto_awal=Decimal("2000000.00"),
            tpp_diperhitungkan=Decimal("2000000.00"),
            pph21_tpp=Decimal("100000.00"),
            pph21_final_jaspel=Decimal("0.00"),
            bpjs_ppu_1pct=Decimal("20000.00"),
            bpjs_apbd_4pct=Decimal("80000.00"),
            tpp_diterima=Decimal("1800000.00"),
            calc_snapshot={"mode": "TER", "pagu_kriteria": {"beban_kerja": "2000000.00"}},
            calculated_at=datetime.now(UTC) if calculated else None,
            created_by=actor.id,
        )
        db.add(detail)
        details.append(detail)

    await db.flush()

    return master, details


class TestApprovePencairan:
    async def test_approve_snapshot_dan_auto_lock(self, db) -> None:
        actor = await create_actor(db)
        master, details = await create_pengajuan(db, actor)

        approval, items = await approve_pencairan(
            db,
            payload=ApproveRequest(
                id_pengajuan=master.id,
                detail_ids=[detail.id for detail in details],
                statement_accepted=True,
            ),
            actor=actor,
        )

        assert approval.status == "APPROVED"
        assert approval.total_pegawai == 2
        assert approval.total_bruto == Decimal("4000000.00")
        assert approval.total_pph21 == Decimal("200000.00")
        assert approval.total_bpjs_ppu == Decimal("40000.00")
        assert approval.total_bpjs_apbd == Decimal("160000.00")
        assert approval.total_diterima == Decimal("3600000.00")
        assert approval.nomor_penetapan.startswith(f"CAIR/{PERIODE}/{UNIT}")
        assert len(items) == 2
        assert all(item.is_active_approved for item in items)

        await db.refresh(master)
        assert master.status_lock is True

        nips = await approved_nips(db, periode=PERIODE, unit_id=UNIT)
        assert nips == sorted([NIP_1, NIP_2])

    async def test_approve_ganda_ditolak(self, db) -> None:
        actor = await create_actor(db)
        master, details = await create_pengajuan(db, actor)
        detail_ids = [detail.id for detail in details]

        await approve_pencairan(
            db,
            payload=ApproveRequest(
                id_pengajuan=master.id,
                detail_ids=detail_ids,
                statement_accepted=True,
            ),
            actor=actor,
        )

        with pytest.raises((ConflictError, BadRequestError)):
            await approve_pencairan(
                db,
                payload=ApproveRequest(
                    id_pengajuan=master.id,
                    detail_ids=detail_ids,
                    statement_accepted=True,
                    nomor_penetapan=f"CAIR/{PERIODE}/{UNIT}/999",
                ),
                actor=actor,
            )

    async def test_approve_baris_belum_dihitung_ditolak(self, db) -> None:
        actor = await create_actor(db)
        master, details = await create_pengajuan(db, actor, calculated=False)

        with pytest.raises(BadRequestError, match="belum dihitung"):
            await approve_pencairan(
                db,
                payload=ApproveRequest(
                    id_pengajuan=master.id,
                    detail_ids=[details[0].id],
                    statement_accepted=True,
                ),
                actor=actor,
            )


class TestRevokePencairan:
    async def test_revoke_menarik_dari_outbound_dan_bisa_approve_ulang(self, db) -> None:
        actor = await create_actor(db)
        master, details = await create_pengajuan(db, actor)
        detail_ids = [detail.id for detail in details]

        approval, _items = await approve_pencairan(
            db,
            payload=ApproveRequest(
                id_pengajuan=master.id,
                detail_ids=detail_ids,
                statement_accepted=True,
            ),
            actor=actor,
        )

        revoked = await revoke_pencairan(
            db,
            approval_id=approval.id,
            reason="Koreksi data TPP (uji integrasi)",
            actor=actor,
        )

        assert revoked.status == "REVOKED"
        assert revoked.revoke_reason == "Koreksi data TPP (uji integrasi)"

        nips = await approved_nips(db, periode=PERIODE, unit_id=UNIT)
        assert NIP_1 not in nips
        assert NIP_2 not in nips

        # Re-approve setelah revoke harus diperbolehkan (partial unique index).
        second, second_items = await approve_pencairan(
            db,
            payload=ApproveRequest(
                id_pengajuan=master.id,
                detail_ids=detail_ids,
                statement_accepted=True,
            ),
            actor=actor,
        )

        assert second.id != approval.id
        assert len(second_items) == 2
        assert await approved_nips(db, periode=PERIODE, unit_id=UNIT) == sorted([NIP_1, NIP_2])
