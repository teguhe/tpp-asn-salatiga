"""Test helper murni & skema Pengajuan TPP (tanpa database)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.models.master_data import MasterTppRecipient
from app.models.tpp_besaran import MasterTppBesaran
from app.schemas.pengajuan import (
    CalculateRequest,
    DetailInputItem,
    GenerateRequest,
    LockRequest,
)
from app.services.pengajuan_service import (
    build_prior_periods,
    is_final_tax_period,
    months_worked,
    normalize_jenis_jabatan,
    resolve_besaran_components,
    should_include_recipient,
)
from fastapi.testclient import TestClient
from pydantic import ValidationError


def make_recipient(**overrides: object) -> MasterTppRecipient:
    data: dict[str, object] = {
        "nip": "198501012010011001",
        "nama": "Ahmad",
        "unit_id": "DINKES",
        "jenis_asn": "PNS",
        "jenis_jabatan": "Fungsional",
        "kelas_jabatan": 7,
        "tmt_spmt": date(2015, 1, 1),
        "raw_payload": {},
    }
    data.update(overrides)

    return MasterTppRecipient(**data)  # type: ignore[arg-type]


def make_besaran(**overrides: object) -> MasterTppBesaran:
    data: dict[str, object] = {
        "periode": "2026-12",
        "induk_id": "DINKES",
        "unit_id": "DINKES",
        "jabatan_id": "JAB-001",
        "jenis_jabatan": "FUNGSIONAL",
        "beban_kerja": Decimal("1000000"),
        "prestasi_kerja": Decimal("900000"),
        "kondisi_kerja": Decimal("800000"),
        "kelangkaan_profesi": Decimal("700000"),
        "tambahan_beban_kerja": Decimal("100000"),
        "tambahan_prestasi_kerja": Decimal("90000"),
        "tambahan_kondisi_kerja": Decimal("80000"),
        "tambahan_kelangkaan_profesi": Decimal("70000"),
    }
    data.update(overrides)

    return MasterTppBesaran(**data)  # type: ignore[arg-type]


class TestNormalizeJenisJabatan:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("Struktural", "STRUKTURAL"),
            ("STRUKTURAL", "STRUKTURAL"),
            ("Fungsional", "FUNGSIONAL"),
            ("fungsional", "FUNGSIONAL"),
            ("Pelaksana", "PELAKSANA"),
            ("PPPK", "PELAKSANA"),
            (None, "PELAKSANA"),
            ("", "PELAKSANA"),
        ],
    )
    def test_pemetaan(self, value: str | None, expected: str) -> None:
        assert normalize_jenis_jabatan(value) == expected


class TestShouldIncludeRecipient:
    def test_tanpa_pengecualian(self) -> None:
        assert should_include_recipient(
            make_recipient(),
            excluded_nips=set(),
            tanggal_aktif_asn=date(2026, 1, 1),
        )

    def test_nip_dikecualikan(self) -> None:
        assert not should_include_recipient(
            make_recipient(),
            excluded_nips={"198501012010011001"},
            tanggal_aktif_asn=None,
        )

    def test_belum_memenuhi_tanggal_aktif(self) -> None:
        assert not should_include_recipient(
            make_recipient(tmt_spmt=date(2026, 6, 1)),
            excluded_nips=set(),
            tanggal_aktif_asn=date(2026, 1, 1),
        )

    def test_tmt_tepat_tanggal_aktif_diizinkan(self) -> None:
        assert should_include_recipient(
            make_recipient(tmt_spmt=date(2026, 1, 1)),
            excluded_nips=set(),
            tanggal_aktif_asn=date(2026, 1, 1),
        )

    def test_tmt_kosong_diizinkan(self) -> None:
        assert should_include_recipient(
            make_recipient(tmt_spmt=None),
            excluded_nips=set(),
            tanggal_aktif_asn=date(2026, 1, 1),
        )


class TestBuildPriorPeriods:
    @pytest.mark.parametrize(
        ("periode", "expected"),
        [
            ("2026-01", []),
            ("2026-02", ["2026-01"]),
            ("2026-03", ["2026-01", "2026-02"]),
            ("2026-12", [f"2026-{month:02d}" for month in range(1, 12)]),
            ("2026-13", [f"2026-{month:02d}" for month in range(1, 13)]),
            ("2026-14", [f"2026-{month:02d}" for month in range(1, 13)]),
        ],
    )
    def test_daftar_periode(self, periode: str, expected: list[str]) -> None:
        assert build_prior_periods(periode) == expected

    def test_format_invalid(self) -> None:
        assert build_prior_periods("invalid") == []


class TestFinalTaxPeriod:
    def test_desember_final(self) -> None:
        assert is_final_tax_period("2026-12", flagged=False) is True

    def test_november_bukan_final(self) -> None:
        assert is_final_tax_period("2026-11", flagged=False) is False

    def test_flag_akhir_periode(self) -> None:
        assert is_final_tax_period("2026-11", flagged=True) is True


class TestMonthsWorked:
    @pytest.mark.parametrize(
        ("tmt", "periode", "expected"),
        [
            (None, "2026-13", None),
            (date(2025, 9, 1), "2026-13", 5),
            (date(2026, 1, 1), "2026-13", 1),
            (date(2020, 1, 1), "2026-13", 12),
            (date(2025, 9, 1), "2026-14", 8),
            (date(2026, 6, 1), "2026-14", 0),
        ],
    )
    def test_hitungan(self, tmt: date | None, periode: str, expected: int | None) -> None:
        assert months_worked(tmt, periode) == expected


class TestResolveBesaran:
    def test_cocok_unit_dan_jenis(self) -> None:
        rows = [make_besaran()]

        result = resolve_besaran_components(rows, make_recipient())

        assert result is not None
        tariff, additional = result
        assert tariff.beban_kerja == Decimal("1000000")
        assert additional.beban_kerja == Decimal("100000")

    def test_tidak_cocok(self) -> None:
        rows = [make_besaran(unit_id="LAIN")]

        assert resolve_besaran_components(rows, make_recipient()) is None

    def test_prioritas_kode_jabatan_dari_raw_payload(self) -> None:
        rows = [
            make_besaran(jabatan_id="JAB-001", beban_kerja=Decimal("1000000")),
            make_besaran(jabatan_id="JAB-002", beban_kerja=Decimal("2000000")),
        ]
        recipient = make_recipient(raw_payload={"kode_jabatan": "jab-002"})

        result = resolve_besaran_components(rows, recipient)

        assert result is not None
        assert result[0].beban_kerja == Decimal("2000000")

    def test_tanpa_kandidat_dan_raw_payload_none(self) -> None:
        rows = [make_besaran(unit_id="DINKES")]
        recipient = make_recipient(raw_payload=None)

        assert resolve_besaran_components(rows, recipient) is not None

    def test_cocok_via_nama_jabatan_struktural(self) -> None:
        rows = [
            make_besaran(
                jenis_jabatan="STRUKTURAL",
                induk_id="117",
                unit_id="117",
                jabatan_id="117",
                nama_jabatan="Kepala Dinas Kebudayaan dan Pariwisata",
                beban_kerja=Decimal("5000000"),
            ),
            make_besaran(
                jenis_jabatan="STRUKTURAL",
                induk_id="117",
                unit_id="121",
                jabatan_id="121",
                nama_jabatan="Kepala Bidang Kebudayaan",
                beban_kerja=Decimal("4000000"),
            ),
        ]
        recipient = make_recipient(
            unit_id="117",
            jenis_jabatan="Struktural",
            nama_jabatan="Kepala Bidang Kebudayaan",
            raw_payload={},
        )

        result = resolve_besaran_components(rows, recipient)

        assert result is not None
        assert result[0].beban_kerja == Decimal("4000000")

    def test_struktural_fallback_jabatan_id_sama_dengan_unit(self) -> None:
        rows = [
            make_besaran(
                jenis_jabatan="STRUKTURAL",
                induk_id="117",
                unit_id="121",
                jabatan_id="121",
                nama_jabatan="Kepala Bidang Kebudayaan",
                beban_kerja=Decimal("4000000"),
            ),
        ]
        recipient = make_recipient(
            unit_id="121",
            jenis_jabatan="Struktural",
            nama_jabatan=None,
            raw_payload={},
        )

        result = resolve_besaran_components(rows, recipient)

        assert result is not None
        assert result[0].beban_kerja == Decimal("4000000")

    def test_jabatan_id_dari_raw_payload_didahulukan(self) -> None:
        rows = [
            make_besaran(
                jenis_jabatan="STRUKTURAL",
                induk_id="117",
                unit_id="117",
                jabatan_id="117",
                nama_jabatan="Kepala Dinas Kebudayaan dan Pariwisata",
                beban_kerja=Decimal("5000000"),
            ),
            make_besaran(
                jenis_jabatan="STRUKTURAL",
                induk_id="117",
                unit_id="121",
                jabatan_id="121",
                nama_jabatan="Kepala Bidang Kebudayaan",
                beban_kerja=Decimal("4000000"),
            ),
        ]
        recipient = make_recipient(
            unit_id="117",
            jenis_jabatan="Struktural",
            nama_jabatan="Kepala Dinas Kebudayaan dan Pariwisata",
            raw_payload={"jabatan_id": "121"},
        )

        result = resolve_besaran_components(rows, recipient)

        assert result is not None
        assert result[0].beban_kerja == Decimal("4000000")


class TestSchemas:
    @pytest.mark.parametrize("periode", ["2026-01", "2026-12", "2026-13", "2026-14"])
    def test_generate_periode_valid(self, periode: str) -> None:
        model = GenerateRequest(periode=periode, unit_id="DINKES")

        assert model.jenis_pengajuan == "INDUK"

    @pytest.mark.parametrize("periode", ["2026-15", "2026-00", "2026-1", "abc"])
    def test_generate_periode_invalid(self, periode: str) -> None:
        with pytest.raises(ValidationError):
            GenerateRequest(periode=periode, unit_id="DINKES")

    def test_generate_batch_di_luar_rentang(self) -> None:
        with pytest.raises(ValidationError):
            GenerateRequest(periode="2026-12", unit_id="DINKES", batch_no=100)

    def test_detail_input_batas(self) -> None:
        with pytest.raises(ValidationError):
            DetailInputItem(id=1, tl1=32)

        with pytest.raises(ValidationError):
            DetailInputItem(id=1, persentase_kehadiran=Decimal("150"))

    def test_detail_input_default_nol(self) -> None:
        model = DetailInputItem(id=1)

        assert model.tl1 == 0
        assert model.jasa_pelayanan == Decimal("0")

    def test_lock_request(self) -> None:
        assert LockRequest(status_lock=True).status_lock is True
        assert LockRequest(status_lock=False, reason="Salah input").reason == "Salah input"

    def test_calculate_default_force_false(self) -> None:
        assert CalculateRequest().force_unclosed_prior_periods is False


class TestPengajuanOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/pengajuan/generate",
            "/api/v1/pengajuan",
            "/api/v1/pengajuan/{master_id}",
            "/api/v1/pengajuan/{master_id}/details",
            "/api/v1/pengajuan/{master_id}/lock",
            "/api/v1/pengajuan/{master_id}/calculate",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
