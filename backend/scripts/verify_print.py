"""Verifikasi visual cetak F4 (Lampiran B.1–B.6, C.1, Bukti, Disiplin).

Skrip ini merender HTML `report_renderer` menjadi PDF memakai Chromium
Playwright (menghormati CSS `@page size`), lalu memeriksa ukuran halaman
PDF dengan `pypdf`:

- Landscape F4: **330 mm × 215 mm** (935,43 pt × 609,45 pt)
- Portrait F4 : **215 mm × 330 mm** (609,45 pt × 935,43 pt)

Contoh:
    python -m scripts.verify_print --out artifacts/print-preview
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from app.services.report_renderer import (
    F4_LANDSCAPE,
    F4_PORTRAIT,
    build_bukti_penetapan,
    build_discipline,
    build_lampiran_b,
    build_special_final,
)
from pypdf import PdfReader

MM_PER_POINT = 25.4 / 72.0
TOLERANCE_POINTS = 3.0

LANDSCAPE_MM = (330.0, 215.0)
PORTRAIT_MM = (215.0, 330.0)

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


@dataclass
class Document:
    code: str
    html: str
    expected_mm: tuple[float, float]
    expected_text: tuple[str, ...] = ()


def build_documents() -> list[Document]:
    """Bangun seluruh dokumen cetak dengan data contoh."""
    documents: list[Document] = []

    for lampiran in ("B1", "B2", "B3", "B4", "B5", "B6"):
        html = build_lampiran_b(lampiran=lampiran, master=MASTER, items=[ITEM], opd=OPD)
        expected = LANDSCAPE_MM if lampiran in {"B1", "B2", "B3"} else PORTRAIT_MM
        documents.append(
            Document(
                code=lampiran,
                html=html,
                expected_mm=expected,
                expected_text=("Lampiran B.", "Ahmad Fauzi", "TOTAL"),
            ),
        )

    documents.append(
        Document(
            code="C1",
            html=build_special_final(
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
            ),
            expected_mm=LANDSCAPE_MM,
            expected_text=("Lampiran C.1", "Ahmad Fauzi"),
        ),
    )

    documents.append(
        Document(
            code="BUKTI",
            html=build_bukti_penetapan(
                approval={
                    "nomor_penetapan": "CAIR/2026-11/DINKES/001",
                    "periode": "2026-11",
                    "unit_id": "DINKES",
                    "total_pegawai": 1,
                    "status": "APPROVED",
                    "approved_by_name": "Admin Dinkes",
                    "pa_nama": OPD["pa_nama"],
                    "pa_nip": OPD["pa_nip"],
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
            ),
            expected_mm=PORTRAIT_MM,
            expected_text=("Bukti Penetapan", "CAIR/2026-11/DINKES/001"),
        ),
    )

    documents.append(
        Document(
            code="DISIPLIN",
            html=build_discipline(periode="2026-11", unit_id="DINKES", items=[ITEM]),
            expected_mm=PORTRAIT_MM,
            expected_text=("Disiplin Kinerja", "Ahmad Fauzi"),
        ),
    )

    return documents


def pdf_page_size_mm(path: Path) -> tuple[float, float]:
    """Ukuran halaman PDF (mm) dari MediaBox halaman pertama."""
    reader = PdfReader(str(path))
    page = reader.pages[0]
    box = page.mediabox

    width = float(box.width) * MM_PER_POINT
    height = float(box.height) * MM_PER_POINT

    return round(width, 2), round(height, 2)


def render_documents(documents: list[Document], out_dir: Path) -> int:
    """Render HTML → PDF lalu verifikasi ukuran halaman."""
    from playwright.sync_api import sync_playwright

    out_dir.mkdir(parents=True, exist_ok=True)
    failures = 0

    print("=" * 78)
    print(f"{'DOKUMEN':<10}{'HALAMAN':<9}{'UKURAN (mm)':<20}{'HARAPAN':<20}{'STATUS'}")
    print("=" * 78)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()

        for document in documents:
            html_path = out_dir / f"{document.code}.html"
            pdf_path = out_dir / f"{document.code}.pdf"
            html_path.write_text(document.html, encoding="utf-8")

            page.set_content(document.html, wait_until="load")
            page.pdf(
                path=str(pdf_path),
                prefer_css_page_size=True,
                print_background=True,
            )

            width, height = pdf_page_size_mm(pdf_path)
            expected_width, expected_height = document.expected_mm
            reader = PdfReader(str(pdf_path))
            pages = len(reader.pages)
            pdf_text = "\n".join(
                (page_content.extract_text() or "") for page_content in reader.pages
            ).lower()
            # Normalisasi supaya kata yang terpotong baris tetap cocok.
            pdf_text = " ".join(pdf_text.split())
            missing = [
                keyword for keyword in document.expected_text if keyword.lower() not in pdf_text
            ]

            within_tolerance = (
                abs(width - expected_width) <= TOLERANCE_POINTS
                and abs(height - expected_height) <= TOLERANCE_POINTS
            )
            problems: list[str] = []

            if not within_tolerance:
                problems.append("UKURAN")

            if missing:
                problems.append("TEKS:" + ",".join(missing))

            status = "OK" if not problems else " | ".join(problems)

            if problems:
                failures += 1

            print(
                f"{document.code:<10}{pages:<9}"
                f"{f'{width:.1f} x {height:.1f}':<20}"
                f"{f'{expected_width:.0f} x {expected_height:.0f}':<20}"
                f"{status}",
            )

        browser.close()

    print("=" * 78)
    print(f"Output: {out_dir.resolve()}")

    # Pastikan CSS @page yang dipakai memang orientasi F4 yang benar.
    assert F4_LANDSCAPE in documents[0].html
    assert F4_PORTRAIT in documents[3].html

    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verifikasi cetak F4 via PDF.")
    parser.add_argument(
        "--out",
        default="artifacts/print-preview",
        help="Direktori output HTML/PDF.",
    )
    args = parser.parse_args(argv)

    return render_documents(build_documents(), Path(args.out))


if __name__ == "__main__":
    sys.exit(main())
