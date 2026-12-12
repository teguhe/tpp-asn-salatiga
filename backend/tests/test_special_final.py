"""Test Master Khusus PPh 21 Final: rumus, skema, template, dan kontrak API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from app.schemas.special_final import SpecialFinalCreate, SpecialFinalUpdate
from app.services.special_final_service import compute_special_final, default_tarif
from app.services.xlsx_templates import (
    SHEET_SPECIAL_FINAL,
    SPECIAL_FINAL_COLUMNS,
    generate_special_final_template,
    read_special_final_rows,
)
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError


class TestComputeSpecialFinal:
    def test_plt_default_20_persen(self) -> None:
        kriteria, pph, diterima = compute_special_final(
            tpp_bk=Decimal("1000000"),
            tpp_pk=Decimal("900000"),
            tpp_kk=Decimal("800000"),
            tpp_kp=Decimal("700000"),
            pot_nrb=Decimal("100000"),
            tarif_pph_final=Decimal("20"),
        )

        assert kriteria == Decimal("3400000.00")
        assert pph == Decimal("680000.00")
        assert diterima == Decimal("2620000.00")

    def test_tarif_nol(self) -> None:
        kriteria, pph, diterima = compute_special_final(
            tpp_bk=Decimal("1000000"),
            tpp_pk=Decimal("0"),
            tpp_kk=Decimal("0"),
            tpp_kp=Decimal("0"),
            pot_nrb=Decimal("0"),
            tarif_pph_final=Decimal("0"),
        )

        assert kriteria == Decimal("1000000.00")
        assert pph == Decimal("0.00")
        assert diterima == Decimal("1000000.00")

    def test_potongan_melebihi_kriteria_tidak_negatif(self) -> None:
        _kriteria, _pph, diterima = compute_special_final(
            tpp_bk=Decimal("100000"),
            tpp_pk=Decimal("0"),
            tpp_kk=Decimal("0"),
            tpp_kp=Decimal("0"),
            pot_nrb=Decimal("200000"),
            tarif_pph_final=Decimal("20"),
        )

        assert diterima == Decimal("0.00")

    @pytest.mark.parametrize(
        ("kategori", "tarif"),
        [
            ("PLT_PLH_PJ", Decimal("20.00")),
            ("TUBEL_BEASISWA", Decimal("0.00")),
            ("PENUGASAN", Decimal("0.00")),
            ("TIDAK_DIKENAL", Decimal("0.00")),
        ],
    )
    def test_default_tarif(self, kategori: str, tarif: Decimal) -> None:
        assert default_tarif(kategori) == tarif


class TestSpecialFinalSchemas:
    def test_payload_valid(self) -> None:
        model = SpecialFinalCreate(
            periode="2026-11",
            unit_id="dinkes",
            kategori="PLT_PLH_PJ",
            nip="198501012010011001",
            nama="Ahmad",
            tarif_pph_final=Decimal("20"),
        )

        assert model.unit_id == "DINKES"
        assert model.tarif_pph_final == Decimal("20")

    @pytest.mark.parametrize("kategori", ["PLT_PLH_PJ", "TUBEL_BEASISWA", "PENUGASAN"])
    def test_kategori_valid(self, kategori: str) -> None:
        model = SpecialFinalCreate(
            periode="2026-11",
            unit_id="DINKES",
            kategori=kategori,
            nip="1",
            nama="A",
        )

        assert model.kategori == kategori

    def test_kategori_invalid(self) -> None:
        with pytest.raises(ValidationError):
            SpecialFinalCreate(
                periode="2026-11",
                unit_id="DINKES",
                kategori="LAINNYA",
                nip="1",
                nama="A",
            )

    def test_tarif_di_luar_rentang(self) -> None:
        with pytest.raises(ValidationError):
            SpecialFinalCreate(
                periode="2026-11",
                unit_id="DINKES",
                kategori="PLT_PLH_PJ",
                nip="1",
                nama="A",
                tarif_pph_final=Decimal("120"),
            )

    def test_update_parsial(self) -> None:
        model = SpecialFinalUpdate(tpp_bk=Decimal("1500000"))

        assert model.model_dump(exclude_unset=True) == {"tpp_bk": Decimal("1500000")}


class TestSpecialFinalTemplate:
    @pytest.fixture
    def template_path(self, tmp_path: Path) -> Path:
        return generate_special_final_template(tmp_path)

    def test_header_lengkap(self, template_path: Path) -> None:
        worksheet = load_workbook(template_path)[SHEET_SPECIAL_FINAL]
        headers = [
            worksheet.cell(row=1, column=index).value
            for index in range(1, len(SPECIAL_FINAL_COLUMNS) + 1)
        ]

        assert headers == [column.label for column in SPECIAL_FINAL_COLUMNS]

    def test_roundtrip(self, template_path: Path) -> None:
        rows, errors = read_special_final_rows(template_path)

        assert errors == []
        assert len(rows) == 1

        row = rows[0]
        assert row["periode"] == "2026-11"
        assert row["kategori"] == "PLT_PLH_PJ"
        assert row["tgl_mulai"] == date(2026, 11, 1)
        assert row["tarif_pph_final"] == Decimal("20.00")
        assert row["tpp_bk"] == Decimal("1000000")

    def test_header_diubah_ditolak(self, template_path: Path) -> None:
        workbook = load_workbook(template_path)
        workbook[SHEET_SPECIAL_FINAL]["A1"] = "PeriodeX"
        modified = template_path.with_name("pph-final-header.xlsx")
        workbook.save(modified)

        with pytest.raises(ValueError, match="Header tidak sesuai template PPh Final"):
            read_special_final_rows(modified)


class TestSpecialFinalOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/special-final-tpp",
            "/api/v1/masters/special-final-tpp/template",
            "/api/v1/masters/special-final-tpp/import",
            "/api/v1/masters/special-final-tpp/calculate",
            "/api/v1/masters/special-final-tpp/{row_id}",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
