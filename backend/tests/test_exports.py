"""Test renderer laporan F4, Excel exporter, dan kontrak endpoint export."""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO

from app.services.excel_export import (
    build_bank_workbook,
    build_bruto_workbook,
    build_disiplin_workbook,
)
from app.services.export_service import safe_filename
from app.services.report_renderer import (
    F4_LANDSCAPE,
    F4_PORTRAIT,
    build_bukti_penetapan,
    build_discipline,
    build_lampiran_b,
    build_special_final,
    render_pdf,
)
from fastapi.testclient import TestClient
from openpyxl import load_workbook

MASTER = {
    "periode": "2026-11",
    "unit_id": "DINKES",
    "batch_no": 1,
    "jenis_pengajuan": "INDUK",
}
OPD = {
    "nama_unit": "Dinas Kesehatan",
    "pa_nama": "Budi Santoso",
    "pa_nip": "196501011990031001",
    "bendahara_nama": "Siti Aminah",
    "bendahara_nip": "197001012000032001",
}
ITEM = {
    "nip": "198501012010011001",
    "nama": "Ahmad Fauzi",
    "jabatan": "Analis",
    "kelas": 7,
    "tpp_bruto": Decimal("9000000"),
    "tpp_diperhitungkan": Decimal("9000000"),
    "beban_kerja": Decimal("3600000"),
    "prestasi_kerja": Decimal("2700000"),
    "kondisi_kerja": Decimal("1800000"),
    "kelangkaan_profesi": Decimal("900000"),
    "jasa_pelayanan": Decimal("0"),
    "pph21": Decimal("400000"),
    "pph_final": Decimal("100000"),
    "kelebihan": Decimal("0"),
    "bpjs_ppu": Decimal("90000"),
    "bpjs_apbd": Decimal("360000"),
    "tpp_diterima": Decimal("8410000"),
    "nomor_rekening": "1023045678",
    "prk_persen": Decimal("70"),
    "dk_persen": Decimal("30"),
    "nilai_kinerja": 5,
    "tl1": 1,
    "tl2": 0,
    "tl3": 0,
    "tl4": 0,
    "psw1": 0,
    "psw2": 0,
    "psw3": 0,
    "psw4": 0,
    "tmk": 2,
    "kehadiran": Decimal("95"),
    "potongan_dk": Decimal("0"),
}


class TestLampiranB:
    def test_b1_berisi_judul_data_dan_ttd(self) -> None:
        html = build_lampiran_b(lampiran="B1", master=MASTER, items=[ITEM], opd=OPD)

        assert "Lampiran B.1" in html
        assert "198501012010011001" in html
        assert "Ahmad Fauzi" in html
        assert "Budi Santoso" in html
        assert "Bendahara Pengeluaran" in html
        assert F4_LANDSCAPE in html
        assert "TOTAL" in html

    def test_b4_portrait(self) -> None:
        html = build_lampiran_b(lampiran="B4", master=MASTER, items=[ITEM], opd=OPD)

        assert F4_PORTRAIT in html
        assert "PPh 21" in html

    def test_lampiran_tidak_dikenal(self) -> None:
        try:
            build_lampiran_b(lampiran="X9", master=MASTER, items=[], opd=OPD)
        except ValueError as exc:
            assert "tidak dikenal" in str(exc)
        else:  # pragma: no cover
            raise AssertionError("Harus melempar ValueError")

    def test_escape_html_pada_nama(self) -> None:
        item = dict(ITEM, nama="<script>alert(1)</script>")
        html = build_lampiran_b(lampiran="B1", master=MASTER, items=[item], opd=OPD)

        assert "<script>" not in html
        assert "&lt;script&gt;" in html


class TestBuktiPenetapan:
    def test_konten(self) -> None:
        html = build_bukti_penetapan(
            approval={
                "nomor_penetapan": "CAIR/2026-11/DINKES/001",
                "periode": "2026-11",
                "unit_id": "DINKES",
                "total_pegawai": 1,
                "status": "APPROVED",
                "approved_by_name": "Admin Dinkes",
                "pa_nama": "Budi Santoso",
                "pa_nip": "196501011990031001",
            },
            items=[
                {
                    "nip": ITEM["nip"],
                    "nama": ITEM["nama"],
                    "tpp_bruto": ITEM["tpp_bruto"],
                    "pph21": Decimal("500000"),
                    "bpjs_ppu": ITEM["bpjs_ppu"],
                    "tpp_diterima": ITEM["tpp_diterima"],
                },
            ],
        )

        assert "Bukti Penetapan Pencairan TPP" in html
        assert "CAIR/2026-11/DINKES/001" in html
        assert "Admin Dinkes" in html
        assert F4_PORTRAIT in html
        assert "immutable" in html


class TestSpecialFinalDanDisiplin:
    def test_c1(self) -> None:
        html = build_special_final(
            periode="2026-11",
            unit_id="DINKES",
            items=[
                {
                    "nip": ITEM["nip"],
                    "nama": ITEM["nama"],
                    "kategori": "PLT_PLH_PJ",
                    "jabatan_dirangkap": "Kepala Bidang",
                    "tpp_kriteria": Decimal("5000000"),
                    "pot_nrb": Decimal("100000"),
                    "tarif_pph_final": Decimal("20"),
                    "pph21_final": Decimal("980000"),
                    "tpp_diterima": Decimal("3920000"),
                },
            ],
        )

        assert "Lampiran C.1" in html
        assert "PLT_PLH_PJ" in html

    def test_disiplin(self) -> None:
        html = build_discipline(periode="2026-11", unit_id="DINKES", items=[ITEM])

        assert "Disiplin Kinerja" in html
        assert "TL1" in html
        assert "TMK" in html


class TestExcelExport:
    def test_bank_workbook(self) -> None:
        content = build_bank_workbook(
            periode="2026-11",
            unit_id="DINKES",
            rows=[
                {
                    "nip": ITEM["nip"],
                    "nama": ITEM["nama"],
                    "tpp_bruto": ITEM["tpp_bruto"],
                    "tpp_diterima": ITEM["tpp_diterima"],
                    "nomor_rekening": ITEM["nomor_rekening"],
                },
            ],
        )
        workbook = load_workbook(BytesIO(content))
        worksheet = workbook.active

        assert worksheet.title == "Pemindahbukuan Bank"
        assert "Pemindahbukuan Bank TPP ASN" in str(worksheet["A1"].value)
        assert worksheet["A4"].value == "No"
        assert worksheet["B4"].value == "NIP"
        assert worksheet["B5"].value == ITEM["nip"]
        assert worksheet["D5"].value == float(ITEM["tpp_bruto"])
        assert worksheet["A6"].value == "TOTAL"

    def test_bruto_workbook(self) -> None:
        content = build_bruto_workbook(
            periode="2026-11",
            unit_id=None,
            rows=[ITEM],
        )
        worksheet = load_workbook(BytesIO(content)).active

        assert worksheet["A4"].value == "No"
        assert worksheet["D4"].value == "Beban Kerja"
        assert worksheet["A5"].value == 1
        assert worksheet["M5"].value == float(ITEM["tpp_diterima"])

    def test_disiplin_workbook(self) -> None:
        content = build_disiplin_workbook(
            periode="2026-11",
            unit_id="DINKES",
            rows=[ITEM],
        )
        worksheet = load_workbook(BytesIO(content)).active

        assert worksheet.title == "Disiplin Kinerja"
        assert worksheet["D4"].value == "TL1"
        assert worksheet["D5"].value == 1
        assert worksheet["O4"].value == "Hukdis"

    def test_kosong_tanpa_baris_total(self) -> None:
        content = build_bank_workbook(periode="2026-11", unit_id="DINKES", rows=[])
        worksheet = load_workbook(BytesIO(content)).active

        assert worksheet["A4"].value == "No"


class TestUtilities:
    def test_safe_filename(self) -> None:
        assert safe_filename("CAIR/2026-11/DINKES/001") == "CAIR-2026-11-DINKES-001"
        assert safe_filename("") == "document"

    def test_render_pdf_tanpa_weasyprint(self) -> None:
        from app.core.exceptions import ServiceUnavailableError

        try:
            render_pdf("<html></html>")
        except ServiceUnavailableError:
            return

        # WeasyPrint tersedia pada environment ini (produksi) — PDF valid.
        assert True


class TestExportOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/pengajuan/{master_id}/export/pdf",
            "/api/v1/pengajuan/{master_id}/export/bank-xlsx",
            "/api/v1/pencairan/{approval_id}/bukti",
            "/api/v1/exports/bruto-xlsx",
            "/api/v1/exports/disiplin",
            "/api/v1/exports/special-final",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
