"""Test template import Master Besaran TPP (siap isi nominal SK 491/2025)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from app.services.xlsx_besaran import (
    BESARAN_COLUMNS,
    BESARAN_TEMPLATE_FILENAME,
    SHEET_BESARAN,
    generate_besaran_template,
    read_besaran_rows,
)
from fastapi.testclient import TestClient
from openpyxl import load_workbook


class TestGenerateTemplate:
    def test_file_dibuat_dengan_header_lengkap(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path)

        assert path.name == BESARAN_TEMPLATE_FILENAME
        assert path.is_file()

        worksheet = load_workbook(path)[SHEET_BESARAN]
        headers = [
            worksheet.cell(row=1, column=index).value
            for index in range(1, len(BESARAN_COLUMNS) + 1)
        ]

        assert headers == [column.label for column in BESARAN_COLUMNS]
        assert len(headers) == 13

    def test_guide_dan_contoh(self, tmp_path: Path) -> None:
        path = generate_besaran_template(tmp_path)
        workbook = load_workbook(path)

        assert "Petunjuk" in workbook.sheetnames
        assert workbook[SHEET_BESARAN].max_row >= 3  # header + 2 contoh


class TestParseRows:
    @pytest.fixture
    def template_path(self, tmp_path: Path) -> Path:
        return generate_besaran_template(tmp_path)

    def test_roundtrip_contoh(self, template_path: Path) -> None:
        rows, errors = read_besaran_rows(template_path)

        assert errors == []
        assert len(rows) == 2

        first = rows[0]
        assert first["periode"] == "2026-12"
        assert first["kode_opd"] == "DINKES"
        assert first["kode_unit"] == "DINKES"
        assert first["kode_jabatan"] == "JAB-ANALIS"
        assert first["jenis_jabatan"] == "PELAKSANA"
        assert first["beban_kerja"] == Decimal("3600000")
        assert first["prestasi_kerja"] == Decimal("2700000")
        assert first["tambahan_beban_kerja"] == Decimal("0")

        assert rows[1]["jenis_jabatan"] == "STRUKTURAL"

    def test_jenis_jabatan_tidak_valid(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        workbook[SHEET_BESARAN]["E2"] = "LAINNYA"
        broken = template_path.with_name("besaran-jenis-salah.xlsx")
        workbook.save(broken)

        rows, errors = read_besaran_rows(broken)

        assert len(rows) == 1  # baris kedua tetap valid
        assert len(errors) == 1
        assert errors[0].column == "Jenis Jabatan"
        assert errors[0].row == 2

    def test_nominal_negatif_ditolak(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        workbook[SHEET_BESARAN]["F2"] = -100
        broken = template_path.with_name("besaran-negatif.xlsx")
        workbook.save(broken)

        _rows, errors = read_besaran_rows(broken)

        assert len(errors) == 1
        assert errors[0].column == "Beban Kerja"
        assert "negatif" in errors[0].message

    def test_header_diubah_ditolak(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        workbook[SHEET_BESARAN]["A1"] = "Bulan"
        broken = template_path.with_name("besaran-header.xlsx")
        workbook.save(broken)

        with pytest.raises(ValueError, match="Header tidak sesuai template Besaran TPP"):
            read_besaran_rows(broken)

    def test_sheet_hilang_ditolak(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        del workbook[SHEET_BESARAN]
        broken = template_path.with_name("besaran-tanpa-sheet.xlsx")
        workbook.save(broken)

        with pytest.raises(ValueError, match="tidak ditemukan"):
            read_besaran_rows(broken)


class TestBesaranImportContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/tpp-besaran/template",
            "/api/v1/masters/tpp-besaran/import",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
