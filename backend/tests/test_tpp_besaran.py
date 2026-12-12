"""Test skema & kontrak API Master Besaran TPP bulanan."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.schemas.tpp_besaran import (
    TppBesaranBulkItem,
    TppBesaranBulkRequest,
    TppBesaranCreate,
    TppBesaranUpdate,
)
from fastapi.testclient import TestClient
from pydantic import ValidationError


def _payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "periode": "2026-12",
        "induk_id": "117",
        "unit_id": "120",
        "jabatan_id": "120",
        "jenis_jabatan": "STRUKTURAL",
        "nama_unit": "Subbagian Umum dan Kepegawaian",
        "nama_jabatan": "Kepala Subbagian Umum dan Kepegawaian",
        "beban_kerja": "1500000",
        "prestasi_kerja": "1200000",
        "kondisi_kerja": "800000",
        "kelangkaan_profesi": "300000",
        "tambahan_beban_kerja": "100000",
        "tambahan_prestasi_kerja": "90000",
        "tambahan_kondisi_kerja": "80000",
        "tambahan_kelangkaan_profesi": "70000",
    }
    base.update(overrides)

    return base


class TestTppBesaranCreate:
    def test_payload_valid(self) -> None:
        model = TppBesaranCreate(**_payload())

        assert model.periode == "2026-12"
        assert model.beban_kerja == Decimal("1500000")
        assert model.jenis_jabatan == "STRUKTURAL"
        assert model.nama_unit == "Subbagian Umum dan Kepegawaian"

    def test_kode_dinormalisasi_uppercase(self) -> None:
        model = TppBesaranCreate(**_payload(induk_id="  117  ", unit_id=" 120 "))

        assert model.induk_id == "117"
        assert model.unit_id == "120"

    def test_nama_dirapikan(self) -> None:
        model = TppBesaranCreate(**_payload(nama_unit="  Subbagian   Umum  "))

        assert model.nama_unit == "Subbagian Umum"

    def test_nominal_default_nol(self) -> None:
        payload = _payload()
        for key in (
            "beban_kerja",
            "prestasi_kerja",
            "kondisi_kerja",
            "kelangkaan_profesi",
            "tambahan_beban_kerja",
            "tambahan_prestasi_kerja",
            "tambahan_kondisi_kerja",
            "tambahan_kelangkaan_profesi",
        ):
            payload.pop(key)

        model = TppBesaranCreate(**payload)

        assert model.beban_kerja == Decimal("0")
        assert model.tambahan_kelangkaan_profesi == Decimal("0")

    @pytest.mark.parametrize("periode", ["2026-13", "2026-00", "2026-1", "26-12", ""])
    def test_periode_invalid(self, periode: str) -> None:
        with pytest.raises(ValidationError):
            TppBesaranCreate(**_payload(periode=periode))

    @pytest.mark.parametrize("jenis", ["STRUKTURAL", "FUNGSIONAL", "PELAKSANA"])
    def test_jenis_jabatan_valid(self, jenis: str) -> None:
        assert TppBesaranCreate(**_payload(jenis_jabatan=jenis)).jenis_jabatan == jenis

    def test_jenis_jabatan_invalid(self) -> None:
        with pytest.raises(ValidationError):
            TppBesaranCreate(**_payload(jenis_jabatan="HONORER"))

    def test_nominal_negatif_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            TppBesaranCreate(**_payload(beban_kerja="-1"))

    def test_kode_kosong_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            TppBesaranCreate(**_payload(induk_id="   "))


class TestTppBesaranUpdate:
    def test_semua_opsional(self) -> None:
        model = TppBesaranUpdate()

        assert model.model_dump(exclude_unset=True) == {}

    def test_perubahan_sebagian(self) -> None:
        model = TppBesaranUpdate(beban_kerja=Decimal("2000000"))

        assert model.model_dump(exclude_unset=True) == {"beban_kerja": Decimal("2000000")}

    def test_nominal_negatif_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            TppBesaranUpdate(kondisi_kerja=Decimal("-5"))


class TestBulkRequest:
    def test_item_dengan_id(self) -> None:
        request = TppBesaranBulkRequest(items=[TppBesaranBulkItem(**_payload(), id=7)])

        assert request.items[0].id == 7

    def test_item_tanpa_id(self) -> None:
        request = TppBesaranBulkRequest(items=[TppBesaranBulkItem(**_payload())])

        assert request.items[0].id is None

    def test_daftar_kosong_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            TppBesaranBulkRequest(items=[])


class TestOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/tpp-besaran",
            "/api/v1/masters/tpp-besaran/summary",
            "/api/v1/masters/tpp-besaran/{besaran_id}",
            "/api/v1/masters/tpp-besaran/bulk",
            "/api/v1/masters/tpp-besaran/template",
            "/api/v1/masters/tpp-besaran/import",
            "/api/v1/masters/units",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
