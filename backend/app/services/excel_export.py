"""Export Excel (.xlsx) — pemindahbukuan bank, TPP bruto, dan disiplin kinerja.

Seluruh builder bersifat murni (menerima list of dict) sehingga dapat
diuji tanpa database. Nominal ditulis sebagai angka dengan format
`#,##0.00` (bukan string) agar dapat dijumlahkan di Excel.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

HEADER_FILL = PatternFill("solid", fgColor="0B4646")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="0B4646")
META_FONT = Font(name="Calibri", size=9, italic=True, color="4B4E54")
BODY_FONT = Font(name="Calibri", size=10)
TOTAL_FONT = Font(name="Calibri", size=10, bold=True)
TOTAL_FILL = PatternFill("solid", fgColor="EAE8E1")
MONEY_FORMAT = "#,##0.00"
INT_FORMAT = "0"
PERCENT_FORMAT = "0.00"


def _decimal(value: Any) -> Decimal:
    """Konversi aman ke Decimal."""
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (ValueError, ArithmeticError):
        return Decimal("0")


def _write_workbook(
    *,
    sheet_title: str,
    doc_title: str,
    periode: str,
    unit_id: str | None,
    columns: Sequence[tuple[str, str, int, str]],
    rows: Sequence[dict[str, Any]],
    totals: dict[str, Any] | None = None,
) -> bytes:
    """Bangun workbook satu sheet dengan header, data, dan baris total."""
    workbook = Workbook()
    worksheet: Worksheet = workbook.active
    worksheet.title = sheet_title[:31]
    width = len(columns)

    # Judul & metadata.
    worksheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=width)
    title_cell = worksheet.cell(row=1, column=1, value=doc_title)
    title_cell.font = TITLE_FONT
    title_cell.alignment = Alignment(horizontal="left", vertical="center")

    meta = f"Periode: {periode}" + (f"  |  OPD: {unit_id}" if unit_id else "")
    meta += f"  |  Dicetak: {datetime.now(UTC).astimezone().strftime('%d/%m/%Y %H:%M')}"
    worksheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=width)
    meta_cell = worksheet.cell(row=2, column=1, value=meta)
    meta_cell.font = META_FONT

    # Header tabel.
    for index, (label, _key, col_width, _kind) in enumerate(columns, start=1):
        cell = worksheet.cell(row=4, column=index, value=label)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        worksheet.column_dimensions[get_column_letter(index)].width = col_width

    worksheet.row_dimensions[4].height = 30

    # Data.
    for row_index, row in enumerate(rows, start=5):
        for column_index, (_label, key, _col_width, kind) in enumerate(columns, start=1):
            raw_value = row.get(key)
            cell = worksheet.cell(row=row_index, column=column_index)

            if kind == "money":
                cell.value = float(_decimal(raw_value))
                cell.number_format = MONEY_FORMAT
                cell.alignment = Alignment(horizontal="right")
            elif kind == "int":
                cell.value = int(_decimal(raw_value))
                cell.number_format = INT_FORMAT
                cell.alignment = Alignment(horizontal="center")
            elif kind == "percent":
                cell.value = float(_decimal(raw_value))
                cell.number_format = PERCENT_FORMAT
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.value = "" if raw_value is None else str(raw_value)

            cell.font = BODY_FONT

    # Baris total.
    if totals:
        total_row = 5 + len(rows)

        for column_index, (_label, key, _col_width, kind) in enumerate(columns, start=1):
            cell = worksheet.cell(row=total_row, column=column_index)
            cell.fill = TOTAL_FILL
            cell.font = TOTAL_FONT

            if column_index == 1:
                cell.value = "TOTAL"
                continue

            if kind == "money":
                cell.value = float(_decimal(totals.get(key)))
                cell.number_format = MONEY_FORMAT
                cell.alignment = Alignment(horizontal="right")
            elif kind == "int":
                cell.value = int(_decimal(totals.get(key)))
                cell.number_format = INT_FORMAT
                cell.alignment = Alignment(horizontal="center")

    last_row = 4 + len(rows) + (1 if totals else 0)
    worksheet.freeze_panes = "A5"

    if rows:
        worksheet.auto_filter.ref = f"A4:{get_column_letter(width)}{4 + len(rows)}"

    worksheet.print_title_rows = "4:4"
    worksheet.page_setup.orientation = "landscape"
    worksheet.page_setup.paperSize = worksheet.PAPERSIZE_A4
    worksheet.sheet_properties.pageSetUpPr.fitToPage = True
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    worksheet.print_area = f"A1:{get_column_letter(width)}{last_row}"

    buffer = BytesIO()
    workbook.save(buffer)

    return buffer.getvalue()


def build_bank_workbook(
    *,
    periode: str,
    unit_id: str | None,
    rows: Sequence[dict[str, Any]],
) -> bytes:
    """Excel pemindahbukuan bank (Nominal TPP Bruto & Diterima + rekening)."""
    columns = [
        ("No", "no", 6, "int"),
        ("NIP", "nip", 22, "text"),
        ("Nama", "nama", 32, "text"),
        ("Nominal TPP Bruto", "tpp_bruto", 20, "money"),
        ("TPP Diterima", "tpp_diterima", 18, "money"),
        ("Nomor Rekening", "nomor_rekening", 22, "text"),
    ]
    data = [
        {"no": index + 1, **row} for index, row in enumerate(rows)
    ]
    totals = {
        "tpp_bruto": sum((_decimal(row.get("tpp_bruto")) for row in data), Decimal("0")),
        "tpp_diterima": sum((_decimal(row.get("tpp_diterima")) for row in data), Decimal("0")),
    }

    return _write_workbook(
        sheet_title="Pemindahbukuan Bank",
        doc_title="Pemindahbukuan Bank TPP ASN",
        periode=periode,
        unit_id=unit_id,
        columns=columns,
        rows=data,
        totals=totals,
    )


def build_bruto_workbook(
    *,
    periode: str,
    unit_id: str | None,
    rows: Sequence[dict[str, Any]],
) -> bytes:
    """Excel TPP Bruto (4 kriteria + potongan + PPh 21 + BPJS + netto)."""
    columns = [
        ("No", "no", 6, "int"),
        ("NIP", "nip", 22, "text"),
        ("Nama", "nama", 32, "text"),
        ("Beban Kerja", "beban_kerja", 16, "money"),
        ("Prestasi Kerja", "prestasi_kerja", 16, "money"),
        ("Kondisi Kerja", "kondisi_kerja", 16, "money"),
        ("Kelangkaan Profesi", "kelangkaan_profesi", 18, "money"),
        ("Jasa Pelayanan", "jasa_pelayanan", 16, "money"),
        ("TPP Bruto", "tpp_bruto", 16, "money"),
        ("PPh 21", "pph21", 14, "money"),
        ("BPJS PPU", "bpjs_ppu", 14, "money"),
        ("BPJS APBD", "bpjs_apbd", 14, "money"),
        ("TPP Diterima", "tpp_diterima", 16, "money"),
    ]
    data = [{"no": index + 1, **row} for index, row in enumerate(rows)]
    money_keys = [key for _label, key, _width, kind in columns if kind == "money"]
    totals = {
        key: sum((_decimal(row.get(key)) for row in data), Decimal("0")) for key in money_keys
    }

    return _write_workbook(
        sheet_title="TPP Bruto",
        doc_title="Rekapitulasi TPP Bruto",
        periode=periode,
        unit_id=unit_id,
        columns=columns,
        rows=data,
        totals=totals,
    )


def build_disiplin_workbook(
    *,
    periode: str,
    unit_id: str | None,
    rows: Sequence[dict[str, Any]],
) -> bytes:
    """Excel Disiplin Kinerja (TL1–TMK, kehadiran, potongan DK)."""
    columns = [
        ("No", "no", 6, "int"),
        ("NIP", "nip", 22, "text"),
        ("Nama", "nama", 32, "text"),
        ("TL1", "tl1", 7, "int"),
        ("TL2", "tl2", 7, "int"),
        ("TL3", "tl3", 7, "int"),
        ("TL4", "tl4", 7, "int"),
        ("PSW1", "psw1", 7, "int"),
        ("PSW2", "psw2", 7, "int"),
        ("PSW3", "psw3", 7, "int"),
        ("PSW4", "psw4", 7, "int"),
        ("TMK", "tmk", 7, "int"),
        ("Kehadiran %", "kehadiran", 13, "percent"),
        ("Potongan DK %", "potongan_dk", 15, "percent"),
        ("Hukdis", "hukdis", 9, "int"),
    ]
    data = [{"no": index + 1, **row} for index, row in enumerate(rows)]
    int_keys = [key for _label, key, _width, kind in columns if kind == "int" and key != "no"]
    totals = {
        key: sum((_decimal(row.get(key)) for row in data), Decimal("0")) for key in int_keys
    }

    return _write_workbook(
        sheet_title="Disiplin Kinerja",
        doc_title="Export Disiplin Kinerja",
        periode=periode,
        unit_id=unit_id,
        columns=columns,
        rows=data,
        totals=totals,
    )
