"""Test PTKP tahunan: skema, lock, template, dan kontrak API."""

from __future__ import annotations

from pathlib import Path

import pytest
from app.schemas.ptkp import (
    PtkpAddNewRequest,
    PtkpAnnualCreate,
    PtkpAnnualUpdate,
    PtkpLockRequest,
)
from app.services.xlsx_templates import (
    PTKP_COLUMNS,
    SHEET_PTKP,
    generate_ptkp_template,
    read_ptkp_rows,
)
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError


class TestPtkpLockRequest:
    def test_pernyataan_diterima(self) -> None:
        assert PtkpLockRequest(statement_accepted=True).statement_accepted is True

    def test_pernyataan_wajib_true(self) -> None:
        with pytest.raises(ValidationError):
            PtkpLockRequest(statement_accepted=False)


class TestPtkpSchemas:
    def test_payload_valid(self) -> None:
        model = PtkpAnnualCreate(
            nip=" 198501012010011001 ",
            nama="Ahmad Fauzi",
            status_kawin="K",
            jumlah_tanggungan=1,
        )

        assert model.nip == "198501012010011001"

    @pytest.mark.parametrize("status", ["TK", "K"])
    def test_status_kawin_valid(self, status: str) -> None:
        model = PtkpAnnualCreate(nip="1", nama="A", status_kawin=status, jumlah_tanggungan=0)

        assert model.status_kawin == status

    def test_status_kawin_invalid(self) -> None:
        with pytest.raises(ValidationError):
            PtkpAnnualCreate(nip="1", nama="A", status_kawin="X", jumlah_tanggungan=0)

    @pytest.mark.parametrize("tanggungan", [-1, 4])
    def test_tanggungan_di_luar_rentang(self, tanggungan: int) -> None:
        with pytest.raises(ValidationError):
            PtkpAnnualCreate(nip="1", nama="A", status_kawin="K", jumlah_tanggungan=tanggungan)

    def test_nip_kosong_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            PtkpAnnualCreate(nip="   ", nama="A", status_kawin="K", jumlah_tanggungan=0)

    def test_update_parsial(self) -> None:
        model = PtkpAnnualUpdate(status_kawin="K", jumlah_tanggungan=2)

        assert model.model_dump(exclude_unset=True) == {
            "status_kawin": "K",
            "jumlah_tanggungan": 2,
        }

    def test_add_new_default_midyear(self) -> None:
        model = PtkpAddNewRequest(
            nip="1",
            nama="A",
            status_kawin="TK",
            jumlah_tanggungan=0,
        )

        assert model.is_midyear_addition is True


class TestPtkpTemplate:
    @pytest.fixture
    def template_path(self, tmp_path: Path) -> Path:
        return generate_ptkp_template(tmp_path)

    def test_header_sesuai_skema(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_PTKP]
        headers = [
            worksheet.cell(row=1, column=index).value
            for index in range(1, len(PTKP_COLUMNS) + 1)
        ]

        assert headers == [column.label for column in PTKP_COLUMNS]

    def test_roundtrip_dan_kategori_ter(self, template_path: Path) -> None:
        rows, errors = read_ptkp_rows(template_path)

        assert errors == []
        assert len(rows) == 4
        assert [row["ter_category"] for row in rows] == ["B", "B", "A", "C"]

        first = rows[0]
        assert first["tahun"] == 2026
        assert first["status_kawin"] == "K"
        assert first["jumlah_tanggungan"] == 1

    def test_baca_dari_bytes(self, template_path: Path) -> None:
        rows, errors = read_ptkp_rows(template_path.read_bytes())

        assert errors == []
        assert len(rows) == 4

    def test_nilai_tidak_valid_menghasilkan_error(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        worksheet = workbook[SHEET_PTKP]

        worksheet["B2"] = ""  # NIP wajib
        worksheet["D2"] = "X"  # status kawin tidak valid
        worksheet["E2"] = 9  # tanggungan di luar 0–3

        invalid_path = template_path.with_name("ptkp-invalid.xlsx")
        workbook.save(invalid_path)

        rows, errors = read_ptkp_rows(invalid_path)

        assert len(rows) == 3
        assert {error.column for error in errors} == {"NIP", "Status Kawin", "Jumlah Tanggungan"}

    def test_header_diubah_ditolak(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        workbook[SHEET_PTKP]["A1"] = "TahunX"

        modified = template_path.with_name("ptkp-header.xlsx")
        workbook.save(modified)

        with pytest.raises(ValueError, match="Header tidak sesuai template PTKP"):
            read_ptkp_rows(modified)


class TestPtkpOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/ptkp",
            "/api/v1/masters/ptkp/template",
            "/api/v1/masters/ptkp/lock",
            "/api/v1/masters/ptkp/import",
            "/api/v1/masters/ptkp/{tahun}",
            "/api/v1/masters/ptkp/{tahun}/lock",
            "/api/v1/masters/ptkp/{tahun}/add-new",
            "/api/v1/masters/ptkp/{row_id}",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
