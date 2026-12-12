"""Test integrasi import Master Besaran TPP (CSV data sumber) ke PostgreSQL."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from app.models.system import MasterUnit
from app.models.tpp_besaran import MasterTppBesaran
from app.services.tpp_besaran_service import import_rows, summary_besaran
from app.services.xlsx_besaran import read_besaran_rows
from sqlalchemy import select

pytestmark = pytest.mark.integration

CSV_STRUKTURAL = (
    "periode;opd_id;unit_id;jabatan_id;jenis_jabatan;nama_unit;nama_jabatan;"
    "beban_kerja;prestasi_kerja;kondisi_kerja;kelangkaan_profesi;"
    "beban_kerja_tambahan;prestasi_kerja_tambahan;kondisi_kerja_tambahan;"
    "kelangkaan_profesi_tambahan\n"
    "2026-12;9001;9001;9001;struktural;Dinas Uji Coba;"
    "Kepala Dinas Uji Coba;0;0;0;0;0;0;0;0\n"
    "2026-12;9001;9002;9002;struktural;Subbagian Uji Coba;"
    "Kepala Subbagian Uji Coba;5000000;4000000;3000000;1500000;0;0;0;0\n"
)


class TestImportBesaranStruktural:
    async def test_import_csv_lalu_upsert(self, db) -> None:
        actor = SimpleNamespace(id=None)

        rows, errors = read_besaran_rows(
            CSV_STRUKTURAL.encode(),
            jenis_jabatan="STRUKTURAL",
            filename="sample_besaran.csv",
        )

        assert errors == []
        assert len(rows) == 2

        created, updated, units = await import_rows(db, rows=rows, actor=actor)  # type: ignore[arg-type]

        assert (created, updated) == (2, 0)
        assert units == 2

        stored = list(
            (
                await db.execute(
                    select(MasterTppBesaran)
                    .where(MasterTppBesaran.periode == "2026-12")
                    .where(MasterTppBesaran.induk_id == "9001")
                    .order_by(MasterTppBesaran.unit_id),
                )
            )
            .scalars()
            .all(),
        )

        assert [row.unit_id for row in stored] == ["9001", "9002"]
        assert stored[0].jabatan_id == "9001"
        assert stored[1].nama_jabatan == "Kepala Subbagian Uji Coba"
        assert stored[1].beban_kerja == 5000000

        unit = await db.get(MasterUnit, "9002")
        assert unit is not None
        assert unit.induk_id == "9001"
        assert unit.nama_unit == "Subbagian Uji Coba"

        # Impor ulang memperbarui baris yang sama (bukan menduplikasi).
        rows[1]["beban_kerja"] = 5_500_000
        created, updated, _units = await import_rows(db, rows=rows, actor=actor)  # type: ignore[arg-type]

        assert (created, updated) == (0, 2)

        refreshed = (
            await db.execute(
                select(MasterTppBesaran)
                .where(MasterTppBesaran.periode == "2026-12")
                .where(MasterTppBesaran.induk_id == "9001")
                .where(MasterTppBesaran.unit_id == "9002"),
            )
        ).scalar_one()

        assert refreshed.beban_kerja == 5_500_000

    async def test_summary_besaran_menghitung_grand_total(self, db) -> None:
        actor = SimpleNamespace(id=None)
        rows, errors = read_besaran_rows(
            CSV_STRUKTURAL.encode(),
            jenis_jabatan="STRUKTURAL",
            filename="sample_besaran.csv",
        )
        assert errors == []

        await import_rows(db, rows=rows, actor=actor)  # type: ignore[arg-type]

        summary = await summary_besaran(db, periode="2026-12")
        struktural = next(item for item in summary if item.jenis_jabatan == "STRUKTURAL")

        assert struktural.jumlah >= 2
        # Baris kedua: 5.000.000 + 4.000.000 + 3.000.000 + 1.500.000.
        assert struktural.total_beban_kerja >= 5_000_000
        assert struktural.grand_total >= 13_500_000
