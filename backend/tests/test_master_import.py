"""Test importer generik master data bulanan (template + parser)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from app.core.exceptions import NotFoundError
from app.services.master_import import (
    SPECS,
    build_template,
    get_spec,
    read_rows,
)
from fastapi.testclient import TestClient
from openpyxl import load_workbook

EXPECTED_MODULES = {
    "salaries",
    "performance",
    "leaves",
    "disciplinary",
    "nrb",
    "period-flags",
}


class TestRegistry:
    def test_semua_modul_terdaftar(self) -> None:
        assert set(SPECS) == EXPECTED_MODULES

    def test_modul_tidak_dikenal(self) -> None:
        with pytest.raises(NotFoundError):
            get_spec("tidak-ada")

    def test_key_fields_unik(self) -> None:
        for spec in SPECS.values():
            assert spec.key_fields, f"{spec.module} tanpa key_fields"
            assert spec.columns, f"{spec.module} tanpa kolom"


class TestTemplateDanParser:
    @pytest.fixture
    def salaries_template(self, tmp_path: Path) -> Path:
        return build_template("salaries", tmp_path)

    def test_template_dibuat(self, salaries_template: Path) -> None:
        assert salaries_template.is_file()
        assert salaries_template.name == "master_salaries_template.xlsx"

    def test_roundtrip_salaries(self, salaries_template: Path) -> None:
        rows, errors = read_rows("salaries", salaries_template)

        assert errors == []
        assert len(rows) == 1

        row = rows[0]
        assert row["periode"] == "2026-11"
        assert row["nip"] == "198501012010011001"
        assert row["gaji_pokok"] == Decimal("4000000")
        assert row["gaji_bruto"] == Decimal("4600000")

    def test_nilai_kinerja_di_luar_rentang(self, tmp_path: Path) -> None:
        template = build_template("performance", tmp_path)
        workbook = load_workbook(template)
        worksheet = workbook[SPECS["performance"].sheet_name]
        worksheet["D2"] = 9  # nilai_kinerja di luar 1–5
        invalid = tmp_path / "performance-invalid.xlsx"
        workbook.save(invalid)

        rows, errors = read_rows("performance", invalid)

        assert rows == []
        assert len(errors) == 1
        assert errors[0].column == "Nilai Kinerja"
        assert errors[0].row == 2

    def test_header_diubah_ditolak(self, tmp_path: Path) -> None:
        template = build_template("nrb", tmp_path)
        workbook = load_workbook(template)
        workbook[SPECS["nrb"].sheet_name]["A1"] = "Bulan"
        modified = tmp_path / "nrb-header.xlsx"
        workbook.save(modified)

        with pytest.raises(Exception, match="Header tidak sesuai template"):
            read_rows("nrb", modified)

    def test_sheet_hilang_ditolak(self, tmp_path: Path) -> None:
        template = build_template("leaves", tmp_path)
        workbook = load_workbook(template)
        del workbook[SPECS["leaves"].sheet_name]
        broken = tmp_path / "leaves-broken.xlsx"
        workbook.save(broken)

        with pytest.raises(Exception, match="tidak ditemukan"):
            read_rows("leaves", broken)


class TestMasterImportOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/{module}/template",
            "/api/v1/masters/{module}/import",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
