"""Test generator & parser template Excel `master_tpp_tariffs`."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from app.services.xlsx_templates import (
    COLUMNS,
    EXAMPLE_ROWS,
    SHEET_DATA,
    SHEET_GUIDE,
    SHEET_REFERENCE,
    TEMPLATE_FILENAME,
    generate_master_tpp_tariffs_template,
    read_master_tpp_tariffs_rows,
)
from openpyxl import load_workbook


@pytest.fixture
def template_path(tmp_path: Path) -> Path:
    """Buat template baru pada direktori sementara."""
    return generate_master_tpp_tariffs_template(tmp_path)


class TestGenerateTemplate:
    def test_file_dibuat(self, template_path: Path) -> None:
        assert template_path.is_file()
        assert template_path.name == TEMPLATE_FILENAME
        assert template_path.stat().st_size > 0

    def test_sheet_lengkap(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)

        assert {SHEET_DATA, SHEET_GUIDE, SHEET_REFERENCE}.issubset(workbook.sheetnames)

    def test_header_sesuai_skema(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_DATA]
        headers = [
            worksheet.cell(row=1, column=index).value for index in range(1, len(COLUMNS) + 1)
        ]

        assert headers == [column.label for column in COLUMNS]

    def test_baris_contoh_terisi(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_DATA]

        assert worksheet.max_row == len(EXAMPLE_ROWS) + 1
        assert worksheet.cell(row=2, column=1).value == 2026
        assert worksheet.cell(row=2, column=2).value == "SETDA"

    def test_freeze_panes_dan_filter(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_DATA]

        assert worksheet.freeze_panes == "A2"
        assert worksheet.auto_filter.ref is not None

    def test_data_validation_terpasang(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_DATA]

        # Minimal: 2 kolom choice + 6 kolom numerik.
        assert len(worksheet.data_validations.dataValidation) >= 8

    def test_komentar_header_ada(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_DATA]

        assert worksheet.cell(row=1, column=1).comment is not None


class TestReadTemplate:
    def test_roundtrip_contoh(self, template_path: Path) -> None:
        rows, errors = read_master_tpp_tariffs_rows(template_path)

        assert errors == []
        assert len(rows) == len(EXAMPLE_ROWS)

        first = rows[0]
        assert first["tahun"] == 2026
        assert first["kategori_opd"] == "SETDA"
        assert first["jenis_asn"] == "PNS"
        assert first["kelas_jabatan"] == 15
        assert first["basic_tpp"] == Decimal("5200000")
        assert first["is_tambahan"] is False

    def test_baris_tpp_tambahan(self, template_path: Path) -> None:
        rows, _errors = read_master_tpp_tariffs_rows(template_path)

        tambahan = [row for row in rows if row["is_tambahan"]]
        assert len(tambahan) == 1
        assert tambahan[0]["nama_jabatan_khusus"].startswith("Kepala Puskesmas")

    def test_unit_id_kosong_menjadi_none(self, template_path: Path) -> None:
        rows, _errors = read_master_tpp_tariffs_rows(template_path)

        assert rows[0]["unit_id"] is None
        assert rows[2]["unit_id"] == "DINKES"

    def test_nilai_tidak_valid_menghasilkan_error(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        worksheet = workbook[SHEET_DATA]

        worksheet["B2"] = "KATEGORI_SALAH"  # kategori_opd
        worksheet["D2"] = ""  # jenis_asn (wajib)
        worksheet["H2"] = -1  # basic_tpp negatif

        invalid_path = template_path.with_name("invalid.xlsx")
        workbook.save(invalid_path)

        rows, errors = read_master_tpp_tariffs_rows(invalid_path)

        # Hanya baris 2 yang tidak valid — baris lain tetap lolos.
        assert len(rows) == len(EXAMPLE_ROWS) - 1
        assert all(row["tahun"] == 2026 for row in rows)
        assert len(errors) == 3
        columns = {error.column for error in errors}
        assert {"Kategori OPD", "Jenis ASN", "Basic TPP"} == columns
        assert all(error.row == 2 for error in errors)

    def test_header_diubah_ditolak(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        worksheet = workbook[SHEET_DATA]
        worksheet["A1"] = "TahunX"

        modified = template_path.with_name("header-berubah.xlsx")
        workbook.save(modified)

        with pytest.raises(ValueError, match="Header tidak sesuai template"):
            read_master_tpp_tariffs_rows(modified)

    def test_sheet_hilang_ditolak(self, tmp_path: Path) -> None:
        workbook = load_workbook(generate_master_tpp_tariffs_template(tmp_path))
        del workbook[SHEET_DATA]

        broken = tmp_path / "tanpa-sheet.xlsx"
        workbook.save(broken)

        with pytest.raises(ValueError, match="tidak ditemukan"):
            read_master_tpp_tariffs_rows(broken)
