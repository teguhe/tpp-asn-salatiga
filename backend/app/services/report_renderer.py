"""Renderer laporan F4 (215mm × 330mm) — HTML print-ready + PDF.

Desain:
- Dokumen dibangun sebagai HTML dengan `@page` F4 (landscape untuk
  Lampiran B.1–B.3 & C.1, portrait untuk B.4–B.6, Bukti Penetapan, dan
  Disiplin Kinerja) sesuai `design.md` §5.7.
- PDF dirender via **WeasyPrint** (dependency produksi). Import bersifat
  lazy agar test HTML berjalan tanpa pustaka sistem (pango/cairo).
- Seluruh helper builder bersifat murni (tanpa database) sehingga mudah
  diuji dan dipakai ulang oleh endpoint export.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from html import escape
from importlib.util import find_spec
from typing import Any

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
F4_LANDSCAPE = "330mm 215mm"
F4_PORTRAIT = "215mm 330mm"

# Metadata tiap lampiran: judul, orientasi, dan kolom tabel.
LAMPIRAN_B: dict[str, dict[str, Any]] = {
    "B1": {
        "title": "Lampiran B.1 — Rekapitulasi TPP per OPD",
        "orientation": "landscape",
        "columns": [
            ("No", "no", "center"),
            ("NIP", "nip", "left"),
            ("Nama", "nama", "left"),
            ("Jabatan", "jabatan", "left"),
            ("Kelas", "kelas", "center"),
            ("TPP Bruto", "tpp_bruto", "right"),
            ("PPh 21", "pph21", "right"),
            ("BPJS PPU", "bpjs_ppu", "right"),
            ("BPJS APBD", "bpjs_apbd", "right"),
            ("TPP Diterima", "tpp_diterima", "right"),
        ],
    },
    "B2": {
        "title": "Lampiran B.2 — Rincian Pagu 4 Kriteria TPP",
        "orientation": "landscape",
        "columns": [
            ("No", "no", "center"),
            ("NIP", "nip", "left"),
            ("Nama", "nama", "left"),
            ("Beban Kerja", "beban_kerja", "right"),
            ("Prestasi Kerja", "prestasi_kerja", "right"),
            ("Kondisi Kerja", "kondisi_kerja", "right"),
            ("Kelangkaan Profesi", "kelangkaan_profesi", "right"),
            ("Jumlah", "tpp_bruto", "right"),
        ],
    },
    "B3": {
        "title": "Lampiran B.3 — Rekapitulasi Potongan PRK 70% & DK 30%",
        "orientation": "landscape",
        "columns": [
            ("No", "no", "center"),
            ("NIP", "nip", "left"),
            ("Nama", "nama", "left"),
            ("Nilai Kinerja", "nilai_kinerja", "center"),
            ("PRK %", "prk_persen", "right"),
            ("DK %", "dk_persen", "right"),
            ("TPP Diperhitungkan", "tpp_diperhitungkan", "right"),
        ],
    },
    "B4": {
        "title": "Lampiran B.4 — Rekapitulasi PPh 21",
        "orientation": "portrait",
        "columns": [
            ("No", "no", "center"),
            ("NIP", "nip", "left"),
            ("Nama", "nama", "left"),
            ("PPh 21 TPP", "pph21", "right"),
            ("PPh Final Jaspel", "pph_final", "right"),
            ("Kelebihan Bayar", "kelebihan", "right"),
        ],
    },
    "B5": {
        "title": "Lampiran B.5 — Rekapitulasi BPJS Kesehatan",
        "orientation": "portrait",
        "columns": [
            ("No", "no", "center"),
            ("NIP", "nip", "left"),
            ("Nama", "nama", "left"),
            ("BPJS PPU 1%", "bpjs_ppu", "right"),
            ("BPJS APBD 4%", "bpjs_apbd", "right"),
        ],
    },
    "B6": {
        "title": "Lampiran B.6 — Rekapitulasi Penerimaan TPP (Netto)",
        "orientation": "portrait",
        "columns": [
            ("No", "no", "center"),
            ("NIP", "nip", "left"),
            ("Nama", "nama", "left"),
            ("Nomor Rekening", "nomor_rekening", "left"),
            ("TPP Diterima", "tpp_diterima", "right"),
        ],
    },
}

BASE_CSS = """
@page {{ size: {size}; margin: 8mm 10mm; }}
* {{ box-sizing: border-box; }}
body {{
  font-family: "Plus Jakarta Sans", "DejaVu Sans", Arial, sans-serif;
  font-size: 8.5pt; color: #000; margin: 0;
}}
h1 {{ font-size: 12pt; margin: 0 0 1mm; text-align: center; text-transform: uppercase; }}
.meta {{ font-size: 8.5pt; margin-bottom: 2mm; }}
.meta table {{ border-collapse: collapse; }}
.meta td {{ padding: 0.4mm 3mm 0.4mm 0; }}
table.data {{ width: 100%; border-collapse: collapse; }}
table.data th, table.data td {{
  border: 0.6pt solid #000; padding: 1.1mm 1.4mm; vertical-align: top;
}}
table.data th {{ background: #EDEDED; font-weight: 700; text-align: center; }}
table.data td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
table.data td.center {{ text-align: center; }}
table.data tr.total td {{ font-weight: 700; background: #F5F5F5; }}
.signature {{ display: flex; justify-content: space-between; margin-top: 10mm; }}
.signature div {{ width: 45%; text-align: center; }}
.signature .space {{ height: 18mm; }}
.note {{ margin-top: 3mm; font-size: 7.5pt; }}
.statement {{ margin: 3mm 0; padding: 2mm; border: 0.6pt solid #000; font-size: 8pt; }}
"""


# ======================================================================
# Helper format
# ======================================================================
def _money(value: Any) -> str:
    """Format rupiah tanpa desimal (`1.234.567`)."""
    if value is None:
        return "0"

    numeric = value if isinstance(value, Decimal) else Decimal(str(value))

    return f"{numeric:,.0f}".replace(",", ".")


def _text(value: Any) -> str:
    """Escape teks untuk HTML."""
    return escape("" if value is None else str(value))


def _document(
    *,
    title: str,
    body: str,
    orientation: str = "landscape",
) -> str:
    """Bungkus konten dengan dokumen HTML F4."""
    size = F4_PORTRAIT if orientation == "portrait" else F4_LANDSCAPE

    return (
        "<!DOCTYPE html><html lang=\"id\"><head><meta charset=\"utf-8\">"
        f"<title>{_text(title)}</title>"
        f"<style>{BASE_CSS.format(size=size)}</style></head><body>{body}</body></html>"
    )


def _table(
    columns: Sequence[tuple[str, str, str]],
    rows: Sequence[dict[str, Any]],
    *,
    totals: dict[str, Any] | None = None,
    money_keys: set[str] | None = None,
) -> str:
    """Bangun tabel HTML dari kolom & baris."""
    money = money_keys or set()
    head = "".join(f"<th>{_text(label)}</th>" for label, _key, _align in columns)
    body_rows: list[str] = []

    for row in rows:
        cells: list[str] = []

        for _label, key, align in columns:
            value = row.get(key)
            css_class = "num" if align == "right" else "center" if align == "center" else ""
            text = _money(value) if key in money and align == "right" else _text(value)
            cells.append(f'<td class="{css_class}">{text}</td>')

        body_rows.append(f"<tr>{''.join(cells)}</tr>")

    if totals:
        cells = []

        for index, (_label, _key, _align) in enumerate(columns):
            value = totals.get(_key) if index > 0 else "TOTAL"

            if index == 0:
                cells.append(f'<td colspan="1" class="center">{_text("TOTAL")}</td>')
                continue

            text = _money(value) if value is not None and _align == "right" else _text(value or "")
            cells.append(f'<td class="{"num" if _align == "right" else ""}">{text}</td>')

        body_rows.append(f'<tr class="total">{"".join(cells)}</tr>')

    return (
        f'<table class="data"><thead><tr>{head}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody></table>'
    )


def _signature_block(
    *,
    left_title: str,
    left_name: str | None,
    left_nip: str | None,
    right_title: str,
    right_name: str | None,
    right_nip: str | None,
) -> str:
    """Blok tanda tangan PA & Bendahara (anti pecah halaman)."""
    def block(title: str, name: str | None, nip: str | None) -> str:
        return (
            f"<div><p>{_text(title)}</p><div class=\"space\"></div>"
            f"<p><strong>{_text(name or '................................')}</strong></p>"
            f"<p>NIP. {_text(nip or '................................')}</p></div>"
        )

    return (
        '<div class="signature">'
        + block(left_title, left_name, left_nip)
        + block(right_title, right_name, right_nip)
        + "</div>"
    )


def _header_meta(meta: dict[str, Any]) -> str:
    """Blok metadata dokumen (periode, OPD, nomor)."""
    rows = "".join(
        f"<tr><td><strong>{_text(label)}</strong></td><td>: {_text(value)}</td></tr>"
        for label, value in meta.items()
    )

    return f'<div class="meta"><table>{rows}</table></div>'


def _generated_at() -> str:
    return datetime.now(UTC).astimezone().strftime("%d/%m/%Y %H:%M")


# ======================================================================
# Builder dokumen
# ======================================================================
def build_lampiran_b(
    *,
    lampiran: str,
    master: dict[str, Any],
    items: Sequence[dict[str, Any]],
    opd: dict[str, Any],
    generated_at: str | None = None,
) -> str:
    """HTML Lampiran B.1–B.6 untuk satu pengajuan OPD."""
    meta = LAMPIRAN_B.get(lampiran.upper())

    if meta is None:
        raise ValueError(f"Lampiran tidak dikenal: {lampiran}")

    rows = [{"no": index + 1, **item} for index, item in enumerate(items)]
    columns = meta["columns"]
    money_keys = {key for _label, key, align in columns if align == "right"} - {
        "kelas",
        "nilai_kinerja",
        "prk_persen",
        "dk_persen",
    }
    totals = {key: sum((_decimal(row.get(key)) for row in rows), ZERO) for key in money_keys}

    for key in ("prk_persen", "dk_persen"):
        if key in totals:
            del totals[key]

    body = (
        f"<h1>{_text(meta['title'])}</h1>"
        + _header_meta(
            {
                "Periode": master.get("periode"),
                "OPD": f"{opd.get('nama_unit') or ''} ({master.get('unit_id')})",
                "Batch": f"#{master.get('batch_no')} ({master.get('jenis_pengajuan')})",
                "Dicetak": generated_at or _generated_at(),
            },
        )
        + _table(columns, rows, totals=totals, money_keys=money_keys)
        + _signature_block(
            left_title="Pengguna Anggaran",
            left_name=opd.get("pa_nama"),
            left_nip=opd.get("pa_nip"),
            right_title="Bendahara Pengeluaran",
            right_name=opd.get("bendahara_nama"),
            right_nip=opd.get("bendahara_nip"),
        )
        + '<p class="note">Dokumen ini dihasilkan otomatis oleh e-TPP ASN '
        "Pemerintah Kota Salatiga.</p>"
    )

    return _document(title=meta["title"], body=body, orientation=meta["orientation"])


def build_bukti_penetapan(
    *,
    approval: dict[str, Any],
    items: Sequence[dict[str, Any]],
    generated_at: str | None = None,
) -> str:
    """HTML Bukti Penetapan Pencairan TPP (snapshot immutable)."""
    columns = [
        ("No", "no", "center"),
        ("NIP", "nip", "left"),
        ("Nama", "nama", "left"),
        ("TPP Bruto", "tpp_bruto", "right"),
        ("PPh 21", "pph21", "right"),
        ("BPJS PPU", "bpjs_ppu", "right"),
        ("TPP Diterima", "tpp_diterima", "right"),
    ]
    rows = [{"no": index + 1, **item} for index, item in enumerate(items)]
    money_keys = {"tpp_bruto", "pph21", "bpjs_ppu", "tpp_diterima"}
    totals = {
        "tpp_bruto": sum((_decimal(row.get("tpp_bruto")) for row in rows), ZERO),
        "pph21": sum((_decimal(row.get("pph21")) for row in rows), ZERO),
        "bpjs_ppu": sum((_decimal(row.get("bpjs_ppu")) for row in rows), ZERO),
        "tpp_diterima": sum((_decimal(row.get("tpp_diterima")) for row in rows), ZERO),
    }

    body = (
        "<h1>Bukti Penetapan Pencairan TPP</h1>"
        + _header_meta(
            {
                "Nomor Penetapan": approval.get("nomor_penetapan"),
                "Periode": approval.get("periode"),
                "OPD": approval.get("unit_id"),
                "Jumlah ASN": approval.get("total_pegawai"),
                "Dicetak": generated_at or _generated_at(),
            },
        )
        + _table(columns, rows, totals=totals, money_keys=money_keys)
        + '<p class="statement">Dengan ini Admin OPD menyatakan bahwa data TPP di atas '
        "telah diverifikasi dan ditetapkan untuk pencairan melalui layanan "
        "Outbound REST API e-TPP ASN Pemerintah Kota Salatiga.</p>"
        + _signature_block(
            left_title="Admin OPD",
            left_name=approval.get("approved_by_name"),
            left_nip=None,
            right_title="Pengguna Anggaran",
            right_name=approval.get("pa_nama"),
            right_nip=approval.get("pa_nip"),
        )
        + '<p class="note">Status: '
        + _text(approval.get("status", "APPROVED"))
        + " — dokumen bersifat immutable.</p>"
    )

    return _document(title="Bukti Penetapan Pencairan TPP", body=body, orientation="portrait")


def build_special_final(
    *,
    periode: str,
    unit_id: str,
    items: Sequence[dict[str, Any]],
    generated_at: str | None = None,
) -> str:
    """HTML Lampiran C.1 — Master Khusus PPh 21 Final."""
    columns = [
        ("No", "no", "center"),
        ("NIP", "nip", "left"),
        ("Nama", "nama", "left"),
        ("Kategori", "kategori", "left"),
        ("Jabatan Dirangkap", "jabatan_dirangkap", "left"),
        ("TPP 4 Kriteria", "tpp_kriteria", "right"),
        ("Pot. NRB", "pot_nrb", "right"),
        ("Tarif PPh Final", "tarif_pph_final", "right"),
        ("PPh Final", "pph21_final", "right"),
        ("TPP Diterima", "tpp_diterima", "right"),
    ]
    rows = [{"no": index + 1, **item} for index, item in enumerate(items)]
    money_keys = {"tpp_kriteria", "pot_nrb", "pph21_final", "tpp_diterima"}
    totals = {key: sum((_decimal(row.get(key)) for row in rows), ZERO) for key in money_keys}

    body = (
        "<h1>Lampiran C.1 — Master Khusus PPh 21 Final</h1>"
        + _header_meta(
            {
                "Periode": periode,
                "OPD": unit_id,
                "Jumlah ASN": len(rows),
                "Dicetak": generated_at or _generated_at(),
            },
        )
        + _table(columns, rows, totals=totals, money_keys=money_keys)
        + '<p class="note">Kategori: PLT_PLH_PJ (20%), TUBEL_BEASISWA (50% basic kelas 7), '
        "PENUGASAN. Dokumen dihasilkan otomatis oleh e-TPP ASN Pemerintah Kota Salatiga.</p>"
    )

    return _document(title="Lampiran C.1 — PPh 21 Final", body=body, orientation="landscape")


def build_discipline(
    *,
    periode: str,
    unit_id: str,
    items: Sequence[dict[str, Any]],
    generated_at: str | None = None,
) -> str:
    """HTML Export Disiplin Kinerja (TL/PSW/TMK/kehadiran/hukdis)."""
    columns = [
        ("No", "no", "center"),
        ("NIP", "nip", "left"),
        ("Nama", "nama", "left"),
        ("TL1", "tl1", "center"),
        ("TL2", "tl2", "center"),
        ("TL3", "tl3", "center"),
        ("TL4", "tl4", "center"),
        ("PSW1", "psw1", "center"),
        ("PSW2", "psw2", "center"),
        ("PSW3", "psw3", "center"),
        ("PSW4", "psw4", "center"),
        ("TMK", "tmk", "center"),
        ("Kehadiran %", "kehadiran", "right"),
        ("Potongan DK %", "potongan_dk", "right"),
    ]
    rows = [{"no": index + 1, **item} for index, item in enumerate(items)]
    totals = {
        "tl1": sum((_decimal(row.get("tl1")) for row in rows), ZERO),
        "tl2": sum((_decimal(row.get("tl2")) for row in rows), ZERO),
        "tl3": sum((_decimal(row.get("tl3")) for row in rows), ZERO),
        "tl4": sum((_decimal(row.get("tl4")) for row in rows), ZERO),
        "psw1": sum((_decimal(row.get("psw1")) for row in rows), ZERO),
        "psw2": sum((_decimal(row.get("psw2")) for row in rows), ZERO),
        "psw3": sum((_decimal(row.get("psw3")) for row in rows), ZERO),
        "psw4": sum((_decimal(row.get("psw4")) for row in rows), ZERO),
        "tmk": sum((_decimal(row.get("tmk")) for row in rows), ZERO),
    }

    body = (
        "<h1>Export Disiplin Kinerja</h1>"
        + _header_meta(
            {
                "Periode": periode,
                "OPD": unit_id,
                "Jumlah ASN": len(rows),
                "Dicetak": generated_at or _generated_at(),
            },
        )
        + _table(columns, rows, totals=totals, money_keys=set())
    )

    return _document(title="Export Disiplin Kinerja", body=body, orientation="portrait")


def _decimal(value: Any) -> Decimal:
    """Konversi aman ke Decimal (0 bila kosong/tidak valid)."""
    if value is None:
        return ZERO

    if isinstance(value, Decimal):
        return value

    try:
        return Decimal(str(value))
    except (ValueError, ArithmeticError):
        return ZERO


# ======================================================================
# Render PDF: WeasyPrint (produksi) dengan fallback Chromium (lokal)
# ======================================================================
_ENGINE_LOCK = threading.Lock()
_ACTIVE_ENGINE: str | None = None
PDF_RENDER_TIMEOUT_SECONDS = 120


def reset_pdf_engine_cache() -> None:
    """Kosongkan cache deteksi mesin PDF (dipakai test)."""
    global _ACTIVE_ENGINE  # noqa: PLW0603

    with _ENGINE_LOCK:
        _ACTIVE_ENGINE = None


def _weasyprint_available() -> bool:
    """True bila WeasyPrint beserta pustaka sistem (pango/cairo) tersedia."""
    try:
        import weasyprint  # noqa: F401, PLC0415
    except (ImportError, OSError):
        return False

    return True


def _chromium_available() -> bool:
    """True bila Playwright Python tersedia (Chromium dipakai untuk fallback)."""
    return find_spec("playwright") is not None


def _detect_engine() -> str:
    """Pilih mesin PDF: WeasyPrint diutamakan, fallback Chromium."""
    global _ACTIVE_ENGINE  # noqa: PLW0603

    with _ENGINE_LOCK:
        if _ACTIVE_ENGINE is not None:
            return _ACTIVE_ENGINE

        if _weasyprint_available():
            _ACTIVE_ENGINE = "weasyprint"
        elif _chromium_available():
            _ACTIVE_ENGINE = "chromium"
            logger.warning(
                "WeasyPrint tidak tersedia; mesin PDF memakai Chromium (Playwright).",
            )
        else:
            raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE)

        return _ACTIVE_ENGINE


def _render_pdf_weasyprint(html: str) -> bytes:
    """Render HTML → PDF via WeasyPrint."""
    from weasyprint import HTML  # noqa: PLC0415

    return HTML(string=html).write_pdf()


def _render_pdf_chromium(html: str) -> bytes:
    """Render HTML → PDF via Chromium headless (Playwright).

    Catatan: memakai Sync API Playwright sehingga harus dijalankan pada
    thread terpisah dari event loop asyncio FastAPI.
    """
    from playwright.sync_api import sync_playwright  # noqa: PLC0415

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)

        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            page.emulate_media(media="print")

            # `prefer_css_page_size` menghormati `@page { size: 330mm 215mm }`
            # (F4) pada stylesheet laporan.
            return page.pdf(print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()


def _render_pdf_chromium_threaded(html: str) -> bytes:
    """Jalankan render Chromium di thread terpisah (aman dari event loop)."""
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_render_pdf_chromium, html)

        return future.result(timeout=PDF_RENDER_TIMEOUT_SECONDS)


_PDF_UNAVAILABLE_MESSAGE = (
    "Mesin PDF (WeasyPrint/Chromium) belum terpasang pada environment ini. "
    "Gunakan endpoint `?format=html` untuk pratinjau cetak."
)


def render_pdf(html: str) -> bytes:
    """Render HTML menjadi PDF F4.

    Urutan mesin:
    1. `PDF_RENDERER=weasyprint` → paksa WeasyPrint (produksi Docker).
    2. `PDF_RENDERER=chromium` → paksa Chromium/Playwright.
    3. `PDF_RENDERER=auto` (default) → WeasyPrint bila tersedia, jika tidak
       fallback Chromium/Playwright, sehingga cetak PDF tetap bisa dipakai
       di pengembangan Windows tanpa pustaka GTK.
    """
    configured = str(settings.pdf_renderer or "auto").lower()

    if configured == "weasyprint":
        try:
            return _render_pdf_weasyprint(html)
        except (ImportError, OSError) as exc:  # pragma: no cover - environment
            raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE) from exc

    if configured == "chromium":
        if not _chromium_available():
            raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE)

        try:
            return _render_pdf_chromium_threaded(html)
        except Exception as exc:  # noqa: BLE001 - pesan ramah ke pengguna
            logger.error("Render PDF Chromium gagal: %s", exc)
            raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE) from exc

    engine = _detect_engine()

    if engine == "weasyprint":
        try:
            return _render_pdf_weasyprint(html)
        except (ImportError, OSError) as exc:
            logger.warning(
                "WeasyPrint gagal dipakai (%s); beralih ke Chromium.",
                exc,
            )

            global _ACTIVE_ENGINE  # noqa: PLW0603

            with _ENGINE_LOCK:
                _ACTIVE_ENGINE = "chromium"

            engine = "chromium"

    if engine == "chromium":
        if not _chromium_available():
            raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE)

        try:
            return _render_pdf_chromium_threaded(html)
        except Exception as exc:  # noqa: BLE001 - pesan ramah ke pengguna
            logger.error("Render PDF Chromium gagal: %s", exc)
            raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE) from exc

    raise ServiceUnavailableError(_PDF_UNAVAILABLE_MESSAGE)


def pdf_response_headers(filename: str) -> dict[str, str]:
    """Header respons unduhan PDF."""
    return {"Content-Disposition": f'attachment; filename="{filename}"'}
