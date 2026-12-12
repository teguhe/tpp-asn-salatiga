"""Test helper murni & skema Penetapan Pencairan TPP / Outbound API."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from app.models.pengajuan import PengajuanDetail
from app.schemas.pencairan import ApproveRequest, ExternalPencairanItem, RevokeRequest
from app.services.pencairan_service import (
    build_history_label,
    build_nomor_penetapan,
    compute_approval_totals,
    find_duplicate_nips,
    split_criteria,
)
from fastapi.testclient import TestClient
from pydantic import ValidationError


def make_detail(**overrides: object) -> PengajuanDetail:
    data: dict[str, object] = {
        "id": 1,
        "id_pengajuan": 10,
        "nip": "198501012010011001",
        "tpp_diperhitungkan": Decimal("9000000"),
        "pph21_tpp": Decimal("400000"),
        "pph21_final_jaspel": Decimal("100000"),
        "bpjs_ppu_1pct": Decimal("90000"),
        "bpjs_apbd_4pct": Decimal("360000"),
        "tpp_diterima": Decimal("8410000"),
        "calc_snapshot": {
            "pagu_kriteria": {
                "beban_kerja": "4000000",
                "prestasi_kerja": "3000000",
                "kondisi_kerja": "2000000",
                "kelangkaan_profesi": "1000000",
            },
            "persen_tpp": "90",
        },
    }
    data.update(overrides)

    return PengajuanDetail(**data)  # type: ignore[arg-type]


class TestNomorPenetapan:
    def test_format(self) -> None:
        assert build_nomor_penetapan("2026-11", "diskomiinfo", 1) == (
            "CAIR/2026-11/DISKOMIINFO/001"
        )

    def test_padding_dan_uppercase(self) -> None:
        assert build_nomor_penetapan("2026-11", "dinkes", 12) == "CAIR/2026-11/DINKES/012"

    def test_sequence_nol_dinormalisasi(self) -> None:
        assert build_nomor_penetapan("2026-11", "dinkes", 0) == "CAIR/2026-11/DINKES/001"


class TestSplitCriteria:
    def test_alokasi_proporsional(self) -> None:
        snapshot = {
            "pagu_kriteria": {
                "beban_kerja": "4000000",
                "prestasi_kerja": "3000000",
                "kondisi_kerja": "2000000",
                "kelangkaan_profesi": "1000000",
            },
            "persen_tpp": "90",
        }

        result = split_criteria(snapshot, Decimal("9000000"))

        assert result == {
            "beban_kerja": Decimal("3600000.00"),
            "prestasi_kerja": Decimal("2700000.00"),
            "kondisi_kerja": Decimal("1800000.00"),
            "kelangkaan_profesi": Decimal("900000.00"),
        }
        assert sum(result.values()) == Decimal("9000000.00")

    def test_koreksi_pembulatan(self) -> None:
        snapshot = {
            "pagu_kriteria": {
                "beban_kerja": "100",
                "prestasi_kerja": "100",
                "kondisi_kerja": "100",
                "kelangkaan_profesi": "100",
            },
            "persen_tpp": "33.33",
        }

        result = split_criteria(snapshot, Decimal("133.33"))

        assert sum(result.values()) == Decimal("133.33")
        assert result["beban_kerja"] == Decimal("33.34")

    def test_tanpa_snapshot_fallback_beban_kerja(self) -> None:
        result = split_criteria(None, Decimal("1000000"))

        assert result["beban_kerja"] == Decimal("1000000")
        assert result["prestasi_kerja"] == Decimal("0")

    def test_snapshot_rusak_fallback(self) -> None:
        result = split_criteria({"pagu_kriteria": "bukan-dict"}, Decimal("500000"))

        assert result["beban_kerja"] == Decimal("500000")


class TestComputeTotals:
    def test_agregat_dua_baris(self) -> None:
        details = [make_detail(), make_detail(id=2, nip="199003152015032002")]

        totals = compute_approval_totals(details)

        assert totals["total_pegawai"] == 2
        assert totals["total_bruto"] == Decimal("18000000.00")
        assert totals["total_pph21"] == Decimal("1000000.00")  # (400k+100k)×2
        assert totals["total_bpjs_ppu"] == Decimal("180000.00")
        assert totals["total_bpjs_apbd"] == Decimal("720000.00")
        assert totals["total_diterima"] == Decimal("16820000.00")

    def test_kosong(self) -> None:
        totals = compute_approval_totals([])

        assert totals["total_pegawai"] == 0
        assert totals["total_bruto"] == Decimal("0.00")


class TestDuplicateNips:
    def test_terdeteksi(self) -> None:
        duplicates = find_duplicate_nips(
            {"111", "222"},
            ["222", "333", "111"],
        )

        assert duplicates == ["111", "222"]

    def test_tidak_ada_duplikat(self) -> None:
        assert find_duplicate_nips({"111"}, ["222"]) == []


class TestHistoryLabel:
    def test_label(self) -> None:
        assert build_history_label("2026-11", 2, "SUSULAN") == (
            "Batch #2 (SUSULAN) — 2026-11"
        )


class TestSchemas:
    def test_approve_valid(self) -> None:
        model = ApproveRequest(
            id_pengajuan=1,
            detail_ids=[1, 2],
            statement_accepted=True,
        )

        assert model.statement_accepted is True

    def test_statement_wajib_true(self) -> None:
        with pytest.raises(ValidationError):
            ApproveRequest(id_pengajuan=1, detail_ids=[1], statement_accepted=False)

    def test_detail_ids_kosong_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            ApproveRequest(id_pengajuan=1, detail_ids=[], statement_accepted=True)

    def test_detail_ids_duplikat_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            ApproveRequest(id_pengajuan=1, detail_ids=[1, 1], statement_accepted=True)

    def test_revoke_alasan_minimal(self) -> None:
        with pytest.raises(ValidationError):
            RevokeRequest(reason="abc")

        assert RevokeRequest(reason="Salah input data").reason == "Salah input data"

    def test_external_item_valid(self) -> None:
        item = ExternalPencairanItem(
            nomor_penetapan="CAIR/2026-11/DINKES/001",
            unit_id="DINKES",
            nip="198501012010011001",
            nama="Ahmad",
            jenis_asn="PNS",
            tpp_bruto=Decimal("9000000"),
            rincian_kriteria={"beban_kerja": Decimal("3600000")},
            tpp_diterima=Decimal("8410000"),
            approved_at=datetime.now(UTC),
        )

        assert item.tpp_bruto == Decimal("9000000")


class TestPencairanOpenApiContract:
    def test_endpoint_internal_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/pencairan/history-options",
            "/api/v1/pencairan/approved-nips",
            "/api/v1/pencairan/approve",
            "/api/v1/pencairan/approvals",
            "/api/v1/pencairan/approvals/{approval_id}",
            "/api/v1/pencairan/{approval_id}/revoke",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"

    def test_endpoint_external_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/external/pencairan/summary",
            "/api/v1/external/pencairan/items",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"

    def test_external_wajib_api_key(self, client: TestClient) -> None:
        response = client.get("/api/v1/external/pencairan/summary?periode=2026-11")

        assert response.status_code == 401
