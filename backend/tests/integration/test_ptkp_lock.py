"""Test integrasi PTKP Hard-Lock (Coretax) & isolasi unit RBAC."""

from __future__ import annotations

import pytest
from app.core.exceptions import ConflictError, ForbiddenError
from app.models.ptkp import MasterPtkpAnnual
from app.models.user import User
from app.schemas.ptkp import PtkpAddNewRequest, PtkpAnnualCreate, PtkpAnnualUpdate
from app.schemas.special_final import SpecialFinalCreate
from app.services.ptkp_service import (
    add_new_asn,
    create_row,
    delete_row,
    ensure_ptkp_editable,
    ensure_ptkp_locked,
    lock_ptkp,
    update_row,
)
from app.services.special_final_service import create_special_final

pytestmark = pytest.mark.integration

TAHUN = 2027


async def create_actor(db, *, role: str = "super_admin", unit_id: str | None = None) -> User:
    actor = User(
        email=f"integration-{role}-{unit_id or 'global'}@salatiga.go.id",
        full_name="Integration Actor",
        role=role,
        unit_id=unit_id,
        custom_permissions=[],
        is_active=True,
    )
    db.add(actor)
    await db.flush()

    return actor


async def create_ptkp_row(db, actor: User) -> MasterPtkpAnnual:
    row = MasterPtkpAnnual(
        tahun=TAHUN,
        nip="198501012010011001",
        nama="Pegawai PTKP Uji",
        status_kawin="K",
        jumlah_tanggungan=1,
        ter_category="B",
    )
    db.add(row)
    await db.flush()

    return row


class TestPtkpHardLock:
    async def test_pasca_lock_ubah_dan_hapus_ditolak(self, db) -> None:
        actor = await create_actor(db)
        row = await create_ptkp_row(db, actor)

        await lock_ptkp(db, tahun=TAHUN, actor=actor)

        await ensure_ptkp_locked(db, TAHUN)

        with pytest.raises(ConflictError):
            await ensure_ptkp_editable(db, TAHUN)

        with pytest.raises(ConflictError):
            await update_row(
                db,
                row_id=row.id,
                payload=PtkpAnnualUpdate(nama="Nama Berubah"),
                actor=actor,
            )

        with pytest.raises(ConflictError):
            await delete_row(db, row_id=row.id, actor=actor)

        with pytest.raises(ConflictError):
            await create_row(
                db,
                tahun=TAHUN,
                payload=PtkpAnnualCreate(
                    nip="199003152015032002",
                    nama="Pegawai Baru",
                    status_kawin="TK",
                    jumlah_tanggungan=0,
                ),
                actor=actor,
            )

    async def test_insert_only_asn_baru_diizinkan_pasca_lock(self, db) -> None:
        actor = await create_actor(db)
        await create_ptkp_row(db, actor)
        await lock_ptkp(db, tahun=TAHUN, actor=actor)

        new_row = await add_new_asn(
            db,
            tahun=TAHUN,
            payload=PtkpAddNewRequest(
                nip="199003152015032002",
                nama="ASN Baru (Insert-Only)",
                status_kawin="TK",
                jumlah_tanggungan=0,
            ),
            actor=actor,
        )

        assert new_row.is_midyear_addition is True
        assert new_row.tahun == TAHUN
        assert new_row.ter_category == "A"

    async def test_lock_dua_kali_ditolak(self, db) -> None:
        actor = await create_actor(db)

        await lock_ptkp(db, tahun=TAHUN, actor=actor)

        with pytest.raises(ConflictError):
            await lock_ptkp(db, tahun=TAHUN, actor=actor)


class TestUnitScopeRbac:
    async def test_admin_opd_tidak_bisa_menulis_unit_lain(self, db) -> None:
        actor = await create_actor(db, role="admin_opd", unit_id="DINKES")
        payload = SpecialFinalCreate(
            periode="2026-12",
            unit_id="SETDA",
            kategori="PLT_PLH_PJ",
            nip="198501012010011001",
            nama="Plt Sekretaris",
            tarif_pph_final=20,
        )

        with pytest.raises(ForbiddenError):
            await create_special_final(db, payload=payload, actor=actor)

    async def test_admin_opd_bisa_menulis_unit_sendiri(self, db) -> None:
        actor = await create_actor(db, role="admin_opd", unit_id="DINKES")
        payload = SpecialFinalCreate(
            periode="2026-12",
            unit_id="DINKES",
            kategori="PLT_PLH_PJ",
            nip="198501012010011001",
            nama="Plt Kepala Dinas",
            tarif_pph_final=20,
        )

        row = await create_special_final(db, payload=payload, actor=actor)

        assert row.unit_id == "DINKES"
        assert row.tpp_kriteria == 0
        assert row.tarif_pph_final == 20
