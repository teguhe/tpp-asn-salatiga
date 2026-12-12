"""Generator & parser template Excel untuk Master Data TPP.

Modul ini menghasilkan template `.xlsx` siap-isi (header, baris contoh,
dropdown validasi, dan panduan) sekaligus menyediakan parser yang
memvalidasi baris sebelum diimpor ke database.

Catatan presisi finansial: seluruh nominal dibaca sebagai `Decimal`,
tidak pernah `float` (lihat `agents.md` ÃƒÆ’Ã¢â‚¬Å¡Ãƒâ€šÃ‚Â§1.2).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any, Literal

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

logger = logging.getLogger(__name__)

TEMPLATE_FILENAME = "master_tpp_tariffs_template.xlsx"
SHEET_DATA = "master_tpp_tariffs"
SHEET_GUIDE = "Petunjuk"
SHEET_REFERENCE = "Referensi"

MAX_DATA_ROW = 2000

# Palet mengikuti design.md (Salatiga Civic Ledger).
HEADER_FILL = PatternFill("solid", fgColor="0B4646")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
GUIDE_TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0B4646")
GUIDE_HEADING_FONT = Font(name="Calibri", size=11, bold=True, color="18191B")
BODY_FONT = Font(name="Calibri", size=10)
EXAMPLE_FILL = PatternFill("solid", fgColor="FFF7D6")
THIN_BORDER = Border(
    left=Side(style="thin", color="D6D3C9"),
    right=Side(style="thin", color="D6D3C9"),
    top=Side(style="thin", color="D6D3C9"),
    bottom=Side(style="thin", color="D6D3C9"),
)

KATEGORI_OPD = ("SETDA", "INSPEKTORAT", "PD_LAINNYA")
JENIS_ASN = ("PNS", "PPPK")
JENIS_JABATAN = ("Struktural", "Fungsional", "Pelaksana", "PPPK")
FLAG_YA_TIDAK = ("YA", "TIDAK")


@dataclass(frozen=True, slots=True)
class ColumnSpec:
    """Spesifikasi satu kolom template."""

    name: str
    label: str
    kind: Literal["int", "decimal", "text", "choice", "date"]
    required: bool
    width: int
    note: str
    example: Any
    choices: tuple[str, ...] = ()
    number_format: str | None = None
    min_value: str | None = None
    max_value: str | None = None


COLUMNS: tuple[ColumnSpec, ...] = (
    ColumnSpec(
        name="tahun",
        label="Tahun",
        kind="int",
        required=True,
        width=8,
        note="Tahun regulasi tarif. Wajib angka 4 digit, contoh 2026.",
        example=2026,
        number_format="0",
        min_value="2000",
        max_value="2100",
    ),
    ColumnSpec(
        name="kategori_opd",
        label="Kategori OPD",
        kind="choice",
        required=True,
        width=18,
        note="Pilih salah satu: SETDA, INSPEKTORAT, atau PD_LAINNYA.",
        example="SETDA",
        choices=KATEGORI_OPD,
    ),
    ColumnSpec(
        name="unit_id",
        label="Unit ID (opsional)",
        kind="text",
        required=False,
        width=18,
        note=(
            "Kosongkan untuk tarif umum per kategori OPD. "
            "Isi kode unit (mis. DINKES) hanya untuk override tarif OPD tertentu."
        ),
        example="",
    ),
    ColumnSpec(
        name="jenis_asn",
        label="Jenis ASN",
        kind="choice",
        required=True,
        width=14,
        note="Pilih PNS atau PPPK.",
        example="PNS",
        choices=JENIS_ASN,
    ),
    ColumnSpec(
        name="jenis_jabatan",
        label="Jenis Jabatan",
        kind="text",
        required=True,
        width=22,
        note="Contoh: Struktural, Fungsional, Pelaksana, atau PPPK.",
        example="Struktural",
    ),
    ColumnSpec(
        name="nama_jabatan_khusus",
        label="Nama Jabatan Khusus (opsional)",
        kind="text",
        required=False,
        width=38,
        note=(
            "Diisi untuk jabatan khusus Lampiran III SK 491/2025 "
            "(mis. Kepala Puskesmas, Koordinator Wilayah)."
        ),
        example="Eselon II (CONTOH)",
    ),
    ColumnSpec(
        name="kelas_jabatan",
        label="Kelas Jabatan",
        kind="int",
        required=True,
        width=14,
        note="Kelas jabatan (angka bulat 1ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ99), sesuai SK 491/2025.",
        example=15,
        number_format="0",
        min_value="1",
        max_value="99",
    ),
    ColumnSpec(
        name="basic_tpp",
        label="Basic TPP",
        kind="decimal",
        required=True,
        width=18,
        note="Nominal Basic TPP (Rupiah). Wajib >= 0.",
        example=5200000,
        number_format="#,##0.00",
        min_value="0",
    ),
    ColumnSpec(
        name="beban_kerja",
        label="Beban Kerja",
        kind="decimal",
        required=False,
        width=16,
        note="Nominal kriteria Beban Kerja (Rupiah). Default 0.",
        example=2600000,
        number_format="#,##0.00",
        min_value="0",
    ),
    ColumnSpec(
        name="prestasi_kerja",
        label="Prestasi Kerja",
        kind="decimal",
        required=False,
        width=16,
        note="Nominal kriteria Prestasi Kerja (Rupiah). Default 0.",
        example=1500000,
        number_format="#,##0.00",
        min_value="0",
    ),
    ColumnSpec(
        name="kondisi_kerja",
        label="Kondisi Kerja",
        kind="decimal",
        required=False,
        width=16,
        note="Nominal kriteria Kondisi Kerja (Rupiah). Default 0.",
        example=900000,
        number_format="#,##0.00",
        min_value="0",
    ),
    ColumnSpec(
        name="kelangkaan_profesi",
        label="Kelangkaan Profesi",
        kind="decimal",
        required=False,
        width=20,
        note="Nominal kriteria Kelangkaan Profesi (Rupiah). Default 0.",
        example=200000,
        number_format="#,##0.00",
        min_value="0",
    ),
    ColumnSpec(
        name="is_tambahan",
        label="TPP Tambahan (YA/TIDAK)",
        kind="choice",
        required=False,
        width=22,
        note=(
            "YA untuk TPP Tambahan Lampiran III (Kepala Puskesmas/Korwil/jabatan khusus), "
            "TIDAK untuk tarif reguler. Default TIDAK."
        ),
        example="TIDAK",
        choices=FLAG_YA_TIDAK,
    ),
)

EXAMPLE_ROWS: tuple[tuple[Any, ...], ...] = (
    (2026, "SETDA", "", "PNS", "Struktural", "Eselon II (CONTOH)", 15, 5200000, 2600000, 1500000, 900000, 200000, "TIDAK"),
    (2026, "INSPEKTORAT", "", "PNS", "Fungsional", "Auditor Ahli Muda (CONTOH)", 7, 3100000, 1200000, 900000, 700000, 300000, "TIDAK"),
    (2026, "PD_LAINNYA", "DINKES", "PNS", "Pelaksana", "Staf Administrasi (CONTOH)", 5, 2400000, 900000, 700000, 500000, 300000, "TIDAK"),
    (2026, "PD_LAINNYA", "", "PPPK", "PPPK", "Guru Ahli Pertama (CONTOH)", 7, 2600000, 1000000, 800000, 500000, 300000, "TIDAK"),
    (2026, "PD_LAINNYA", "DINKES", "PNS", "Struktural", "Kepala Puskesmas ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â Lampiran III (CONTOH)", 11, 1500000, 600000, 500000, 300000, 100000, "YA"),
)


@dataclass(frozen=True, slots=True)
class RowValidationError:
    """Satu kesalahan validasi pada baris template."""

    row: int
    column: str
    message: str

    def __str__(self) -> str:
        return f"Baris {self.row}, kolom '{self.column}': {self.message}"


# ======================================================================
# Generator
# ======================================================================
def _write_data_sheet(
    worksheet: Worksheet,
    columns: tuple[ColumnSpec, ...] = COLUMNS,
    example_rows: tuple[tuple[Any, ...], ...] = EXAMPLE_ROWS,
) -> None:
    """Tulis header, baris contoh, dan validasi pada sheet data."""
    for index, column in enumerate(columns, start=1):
        cell = worksheet.cell(row=1, column=index, value=column.label)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
        cell.comment = Comment(column.note, "e-TPP ASN")
        worksheet.column_dimensions[get_column_letter(index)].width = column.width

    worksheet.row_dimensions[1].height = 34
    worksheet.freeze_panes = "A2"

    for row_index, row_values in enumerate(example_rows, start=2):
        for column_index, value in enumerate(row_values, start=1):
            column = columns[column_index - 1]
            cell = worksheet.cell(row=row_index, column=column_index, value=value)
            cell.fill = EXAMPLE_FILL
            cell.font = BODY_FONT
            cell.border = THIN_BORDER

            if column.number_format:
                cell.number_format = column.number_format

            cell.alignment = Alignment(
                horizontal="right" if column.kind in {"int", "decimal"} else "left",
                vertical="center",
            )

    worksheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}1"

    # --- Data validation (dropdown & rentang angka) ---
    for index, column in enumerate(columns, start=1):
        letter = get_column_letter(index)
        cell_range = f"{letter}2:{letter}{MAX_DATA_ROW}"

        if column.kind == "choice" and column.choices:
            validation = DataValidation(
                type="list",
                formula1='"' + ",".join(column.choices) + '"',
                allow_blank=not column.required,
                showDropDown=False,
            )
            validation.error = (
                f"Nilai harus salah satu dari: {', '.join(column.choices)}."
            )
            validation.errorTitle = f"{column.label} tidak valid"
            validation.prompt = column.note
            validation.promptTitle = column.label
            validation.showErrorMessage = True
            validation.showInputMessage = True
            worksheet.add_data_validation(validation)
            validation.add(cell_range)
            continue

        if column.kind in {"int", "decimal"}:
            validation = DataValidation(
                type="whole" if column.kind == "int" else "decimal",
                operator="between" if column.min_value and column.max_value else "greaterThanOrEqual",
                formula1=column.min_value or "0",
                formula2=column.max_value,
                allow_blank=not column.required,
            )
            validation.error = (
                f"Nilai harus berupa angka{' antara ' + column.min_value + ' dan ' + column.max_value if column.max_value else ' >= ' + (column.min_value or '0')}."
            )
            validation.errorTitle = f"{column.label} tidak valid"
            validation.showErrorMessage = True
            worksheet.add_data_validation(validation)
            validation.add(cell_range)


def _write_guide_sheet(worksheet: Worksheet) -> None:
    """Tulis sheet panduan pengisian."""
    worksheet.column_dimensions["A"].width = 4
    worksheet.column_dimensions["B"].width = 110

    lines: list[tuple[str, bool]] = [
        ("TEMPLATE MASTER TARIF TPP (master_tpp_tariffs)", True),
        ("e-TPP ASN Pemerintah Kota Salatiga ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â SK Wali Kota No. 800.1.12/491/2025", False),
        ("", False),
        ("CARA PENGISIAN", True),
        ("1. Isi data pada sheet 'master_tpp_tariffs' (baris 1 = header, JANGAN diubah).", False),
        ("2. Baris 2ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ6 adalah CONTOH (latar kuning) ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â hapus atau timpa dengan data resmi SK 491/2025.", False),
        ("3. Satu baris = satu kombinasi tarif (tahun, kategori OPD, unit, jenis ASN, jenis jabatan, kelas).", False),
        ("4. Seluruh nominal Rupiah diisi ANGKA murni tanpa 'Rp', titik, atau koma pemisah ribuan.", False),
        ("   Contoh benar: 5200000 ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â contoh salah: Rp 5.200.000", False),
        ("5. Jangan menambah/mengubah urutan atau nama kolom.", False),
        ("6. Setelah selesai, simpan sebagai .xlsx lalu unggah melalui menu Import Master TPP.", False),
        ("", False),
        ("ATURAN NILAI", True),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Tahun            : 4 digit, contoh 2026.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Kategori OPD     : SETDA | INSPEKTORAT | PD_LAINNYA.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Unit ID          : kosongkan untuk tarif umum; isi kode OPD untuk override tarif khusus OPD.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Jenis ASN        : PNS | PPPK.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Jenis Jabatan    : Struktural | Fungsional | Pelaksana | PPPK.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Nama Jabatan     : diisi untuk jabatan khusus Lampiran III (Kepala Puskesmas, Korwil, dsb.).", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Kelas Jabatan    : bilangan bulat 1ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã…â€œ99.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Basic TPP        : nominal >= 0 (wajib).", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Beban/Prestasi/Kondisi/Kelangkaan : nominal >= 0 (opsional, default 0).", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ TPP Tambahan     : YA (Lampiran III) | TIDAK (reguler).", False),
        ("", False),
        ("CATATAN PENTING", True),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Database menyimpan presisi NUMERIC(15,2) ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â hindari pembulatan manual.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Data TER PPh 21 (PP 58/2023) sudah tersedia terpisah dan TIDAK diisi di sini.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Baris dengan kolom wajib kosong atau di luar aturan akan ditolak saat import.", False),
        ("ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â¢ Simpan berkas ini sebagai arsip dasar hukum tarif yang Anda gunakan.", False),
    ]

    for row_index, (text, is_heading) in enumerate(lines, start=1):
        cell = worksheet.cell(row=row_index, column=2, value=text)
        cell.font = (
            GUIDE_TITLE_FONT
            if row_index == 1
            else (GUIDE_HEADING_FONT if is_heading else BODY_FONT)
        )
        cell.alignment = Alignment(vertical="center", wrap_text=False)


def _write_reference_sheet(worksheet: Worksheet) -> None:
    """Tulis daftar nilai referensi (dropdown)."""
    worksheet.column_dimensions["A"].width = 26
    worksheet.column_dimensions["B"].width = 46

    header = worksheet.cell(row=1, column=1, value="Kategori OPD")
    header.fill = HEADER_FILL
    header.font = HEADER_FONT
    header2 = worksheet.cell(row=1, column=2, value="Keterangan")
    header2.fill = HEADER_FILL
    header2.font = HEADER_FONT

    references = [
        ("SETDA", "Sekretariat Daerah"),
        ("INSPEKTORAT", "Inspektorat Daerah"),
        ("PD_LAINNYA", "Perangkat Daerah lainnya (dinas/badan/kecamatan)"),
        ("", ""),
        ("Jenis ASN", ""),
        ("PNS", "Pegawai Negeri Sipil (termasuk CPNS)"),
        ("PPPK", "Pegawai Pemerintah dengan Perjanjian Kerja"),
        ("", ""),
        ("Jenis Jabatan", ""),
        ("Struktural", "Jabatan struktural (eselon)"),
        ("Fungsional", "Jabatan fungsional/ahli"),
        ("Pelaksana", "Jabatan pelaksana/staf"),
        ("PPPK", "Jabatan PPPK"),
        ("", ""),
        ("TPP Tambahan", ""),
        ("YA", "TPP Tambahan Lampiran III SK 491/2025"),
        ("TIDAK", "Tarif reguler (default)"),
    ]

    for row_index, (value, description) in enumerate(references, start=2):
        worksheet.cell(row=row_index, column=1, value=value).font = BODY_FONT
        worksheet.cell(row=row_index, column=2, value=description).font = BODY_FONT


def generate_master_tpp_tariffs_template(output_dir: Path | str) -> Path:
    """Buat file template `master_tpp_tariffs_template.xlsx` dan kembalikan path-nya."""
    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / TEMPLATE_FILENAME

    workbook = Workbook()

    data_sheet = workbook.active
    data_sheet.title = SHEET_DATA

    _write_data_sheet(data_sheet, COLUMNS, EXAMPLE_ROWS)
    _write_guide_sheet(workbook.create_sheet(SHEET_GUIDE))
    _write_reference_sheet(workbook.create_sheet(SHEET_REFERENCE))

    workbook.properties.title = "Template Master Tarif TPP ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â e-TPP ASN Salatiga"
    workbook.properties.creator = "Teguh Prasetyo"
    workbook.properties.subject = "Master TPP Tariffs (SK 800.1.12/491/2025)"
    workbook.properties.description = (
        "Template pengisian tarif Basic & Besaran TPP 2026. "
        "Baris contoh wajib diganti data resmi."
    )

    workbook.save(target)
    logger.info("Template dibuat: %s", target)

    return target


# ======================================================================
# Parser & Validator (dipakai importer Phase 4)
# ======================================================================
def _empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _to_int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("nilai boolean tidak valid untuk angka")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError("harus bilangan bulat")
        return int(value)

    text = str(value).strip().replace(".", "").replace(",", ".")
    return int(Decimal(text))


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("nilai boolean tidak valid untuk nominal")

    return Decimal(str(value).strip())


def _to_date(value: Any) -> date:
    """Konversi sel menjadi date (menerima date/datetime/ISO string)."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    text = str(value).strip()

    if not text:
        raise ValueError("tanggal wajib diisi")

    normalized = text[:10]

    try:
        return date.fromisoformat(normalized)
    except ValueError as exc:
        # Dukung format dd/mm/yyyy.
        if "/" in normalized:
            parts = normalized.split("/")

            if len(parts) == 3:
                day, month, year = (int(part) for part in parts)

                return date(year, month, day)

        raise ValueError("format tanggal harus YYYY-MM-DD") from exc


def read_master_tpp_tariffs_rows(
    path: Path | str,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    """Baca & validasi file template yang sudah diisi.

    Returns:
        Tuple `(rows, errors)`. `rows` hanya berisi baris valid.
    """
    workbook = load_workbook(Path(path), data_only=True, read_only=False)

    if SHEET_DATA not in workbook.sheetnames:
        raise ValueError(f"Sheet '{SHEET_DATA}' tidak ditemukan pada berkas.")

    worksheet = workbook[SHEET_DATA]
    errors: list[RowValidationError] = []

    expected_headers = [column.label for column in COLUMNS]
    actual_headers = [
        worksheet.cell(row=1, column=index).value for index in range(1, len(COLUMNS) + 1)
    ]

    if [str(header).strip() if header is not None else "" for header in actual_headers] != (
        expected_headers
    ):
        raise ValueError(
            "Header tidak sesuai template. Kolom yang diharapkan: "
            + ", ".join(expected_headers),
        )

    rows: list[dict[str, Any]] = []

    for row_index in range(2, worksheet.max_row + 1):
        values = [
            worksheet.cell(row=row_index, column=index).value
            for index in range(1, len(COLUMNS) + 1)
        ]

        if all(_empty(value) for value in values):
            continue

        record: dict[str, Any] = {}
        row_has_error = False

        for column, raw_value in zip(COLUMNS, values, strict=True):
            try:
                if _empty(raw_value):
                    if column.required:
                        raise ValueError("wajib diisi")

                    record[column.name] = (
                        "TIDAK"
                        if column.name == "is_tambahan"
                        else ("" if column.kind == "text" else None)
                    )
                    continue

                if column.kind == "int":
                    parsed = _to_int(raw_value)

                    if column.min_value and parsed < int(column.min_value):
                        raise ValueError(f"minimal {column.min_value}")
                    if column.max_value and parsed > int(column.max_value):
                        raise ValueError(f"maksimal {column.max_value}")

                    record[column.name] = parsed
                elif column.kind == "decimal":
                    parsed_decimal = _to_decimal(raw_value)

                    if parsed_decimal < 0:
                        raise ValueError("tidak boleh negatif")

                    record[column.name] = parsed_decimal
                elif column.kind == "choice":
                    text = str(raw_value).strip().upper()

                    if column.choices and text not in column.choices:
                        raise ValueError(
                            f"harus salah satu dari: {', '.join(column.choices)}",
                        )

                    record[column.name] = text
                else:
                    record[column.name] = str(raw_value).strip()
            except (ValueError, InvalidOperation) as exc:
                row_has_error = True
                errors.append(
                    RowValidationError(
                        row=row_index,
                        column=column.label,
                        message=str(exc),
                    ),
                )

        if not row_has_error:
            # Normalisasi default numerik opsional.
            for column in COLUMNS:
                if column.kind == "decimal" and record.get(column.name) is None:
                    record[column.name] = Decimal("0")

            record["unit_id"] = record.get("unit_id") or None
            record["nama_jabatan_khusus"] = record.get("nama_jabatan_khusus") or None
            record["is_tambahan"] = record.get("is_tambahan") == "YA"
            rows.append(record)

    return rows, errors

# ======================================================================
# Template PTKP Tahunan (Hard-Lock Coretax)
# ======================================================================
PTKP_TEMPLATE_FILENAME = "master_ptkp_annual_template.xlsx"
SHEET_PTKP = "master_ptkp_annual"

PTKP_COLUMNS: tuple[ColumnSpec, ...] = (
    ColumnSpec(
        name="tahun",
        label="Tahun",
        kind="int",
        required=True,
        width=8,
        note="Tahun PTKP, contoh 2026.",
        example=2026,
        number_format="0",
        min_value="2000",
        max_value="2100",
    ),
    ColumnSpec(
        name="nip",
        label="NIP",
        kind="text",
        required=True,
        width=22,
        note="NIP 18 digit (tanpa spasi).",
        example="198501012010011001",
    ),
    ColumnSpec(
        name="nama",
        label="Nama",
        kind="text",
        required=True,
        width=32,
        note="Nama lengkap ASN.",
        example="Ahmad Fauzi, S.Kom. (CONTOH)",
    ),
    ColumnSpec(
        name="status_kawin",
        label="Status Kawin",
        kind="choice",
        required=True,
        width=14,
        note="TK (Tidak Kawin) atau K (Kawin).",
        example="K",
        choices=("TK", "K"),
    ),
    ColumnSpec(
        name="jumlah_tanggungan",
        label="Jumlah Tanggungan",
        kind="int",
        required=True,
        width=20,
        note="Jumlah tanggungan 0-3 orang.",
        example=1,
        number_format="0",
        min_value="0",
        max_value="3",
    ),
)

PTKP_EXAMPLE_ROWS: tuple[tuple[Any, ...], ...] = (
    (2026, "198501012010011001", "Ahmad Fauzi, S.Kom. (CONTOH)", "K", 1),
    (2026, "199003152015032002", "Siti Nurhaliza, S.E. (CONTOH)", "K", 2),
    (2026, "198712202012041003", "Budi Santoso, S.Sos. (CONTOH)", "TK", 0),
    (2026, "199505102019011004", "Dewi Lestari, S.Pd. (CONTOH)", "K", 3),
)


def _write_ptkp_guide(worksheet: Worksheet) -> None:
    """Tulis panduan pengisian template PTKP."""
    worksheet.column_dimensions["A"].width = 4
    worksheet.column_dimensions["B"].width = 110

    lines: list[tuple[str, bool]] = [
        ("TEMPLATE PTKP TAHUNAN (master_ptkp_annual)", True),
        ("e-TPP ASN Pemerintah Kota Salatiga - Hard-Lock Coretax", False),
        ("", False),
        ("CARA PENGISIAN", True),
        ("1. Isi data pada sheet 'master_ptkp_annual' (baris 1 = header, JANGAN diubah).", False),
        ("2. Baris 2-5 adalah CONTOH - hapus atau timpa dengan data resmi Coretax.", False),
        ("3. Kategori TER (A/B/C) dihitung otomatis dari status kawin + jumlah tanggungan.", False),
        ("4. NIP wajib unik per tahun (satu baris per NIP).", False),
        ("", False),
        ("ATURAN NILAI", True),
        ("- Tahun            : 4 digit, contoh 2026.", False),
        ("- Status Kawin     : TK | K.", False),
        ("- Jumlah Tanggungan: 0 | 1 | 2 | 3.", False),
        ("", False),
        ("PEMETAAN KATEGORI TER (PP 58/2023)", True),
        ("- A: TK/0, TK/1, K/0", False),
        ("- B: TK/2, TK/3, K/1, K/2", False),
        ("- C: K/3", False),
        ("", False),
        ("ALUR HARD-LOCK", True),
        ("1. Import seluruh data PTKP tahun berjalan.", False),
        ("2. Verifikasi data terhadap aplikasi Coretax.", False),
        ("3. Kunci PTKP melalui menu PTKP Tahunan (wajib menyatakan kesiapan Coretax).", False),
        ("4. Setelah terkunci: data read-only; ASN baru hanya via mode Insert-Only.", False),
        ("5. Generate Data & Proses Hitung periode Januari tahun tersebut baru dapat dijalankan.", False),
        ("", False),
        ("Catatan: database menyimpan presisi NUMERIC(15,2); hindari pembulatan manual.", False),
    ]

    for row_index, (text, is_heading) in enumerate(lines, start=1):
        cell = worksheet.cell(row=row_index, column=2, value=text)
        cell.font = (
            GUIDE_TITLE_FONT
            if row_index == 1
            else (GUIDE_HEADING_FONT if is_heading else BODY_FONT)
        )
        cell.alignment = Alignment(vertical="center", wrap_text=False)


def generate_ptkp_template(output_dir: Path | str) -> Path:
    """Buat file template `master_ptkp_annual_template.xlsx`."""
    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / PTKP_TEMPLATE_FILENAME

    workbook = Workbook()
    data_sheet = workbook.active
    data_sheet.title = SHEET_PTKP

    _write_data_sheet(data_sheet, PTKP_COLUMNS, PTKP_EXAMPLE_ROWS)
    _write_ptkp_guide(workbook.create_sheet(SHEET_GUIDE))

    workbook.properties.title = "Template PTKP Tahunan - e-TPP ASN Salatiga"
    workbook.properties.creator = "Teguh Prasetyo"
    workbook.properties.subject = "Master PTKP Tahunan (Hard-Lock Coretax)"

    workbook.save(target)
    logger.info("Template PTKP dibuat: %s", target)

    return target


def read_ptkp_rows(
    source: Path | str | bytes,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    """Baca & validasi file template PTKP yang sudah diisi.

    Returns:
        Tuple `(rows, errors)`; `rows` hanya berisi baris valid dengan
        `ter_category` yang sudah diturunkan.
    """
    from app.services.tax_engine import ter_category as derive_ter_category

    workbook = (
        load_workbook(BytesIO(source), data_only=True, read_only=False)
        if isinstance(source, bytes)
        else load_workbook(Path(source), data_only=True, read_only=False)
    )

    if SHEET_PTKP not in workbook.sheetnames:
        raise ValueError(f"Sheet '{SHEET_PTKP}' tidak ditemukan pada berkas.")

    worksheet = workbook[SHEET_PTKP]
    errors: list[RowValidationError] = []

    expected_headers = [column.label for column in PTKP_COLUMNS]
    actual_headers = [
        worksheet.cell(row=1, column=index).value for index in range(1, len(PTKP_COLUMNS) + 1)
    ]

    if [str(header).strip() if header is not None else "" for header in actual_headers] != (
        expected_headers
    ):
        raise ValueError(
            "Header tidak sesuai template PTKP. Kolom yang diharapkan: "
            + ", ".join(expected_headers),
        )

    rows: list[dict[str, Any]] = []

    for row_index in range(2, worksheet.max_row + 1):
        values = [
            worksheet.cell(row=row_index, column=index).value
            for index in range(1, len(PTKP_COLUMNS) + 1)
        ]

        if all(_empty(value) for value in values):
            continue

        record: dict[str, Any] = {}
        row_has_error = False

        for column, raw_value in zip(PTKP_COLUMNS, values, strict=True):
            try:
                if _empty(raw_value):
                    raise ValueError("wajib diisi")

                if column.kind == "int":
                    parsed = _to_int(raw_value)

                    if column.min_value and parsed < int(column.min_value):
                        raise ValueError(f"minimal {column.min_value}")
                    if column.max_value and parsed > int(column.max_value):
                        raise ValueError(f"maksimal {column.max_value}")

                    record[column.name] = parsed
                elif column.kind == "choice":
                    text = str(raw_value).strip().upper()

                    if column.choices and text not in column.choices:
                        raise ValueError(f"harus salah satu dari: {', '.join(column.choices)}")

                    record[column.name] = text
                else:
                    record[column.name] = str(raw_value).strip()
            except (ValueError, InvalidOperation) as exc:
                row_has_error = True
                errors.append(
                    RowValidationError(row=row_index, column=column.label, message=str(exc)),
                )

        if not row_has_error:
            record["ter_category"] = derive_ter_category(
                str(record["status_kawin"]),
                int(record["jumlah_tanggungan"]),
            )
            rows.append(record)

    return rows, errors
# ======================================================================
# Template Master Khusus PPh 21 Final
# ======================================================================
SPECIAL_FINAL_TEMPLATE_FILENAME = "master_special_final_tpp_template.xlsx"
SHEET_SPECIAL_FINAL = "master_special_final_tpp"
KATEGORI_FINAL_CHOICES = ("PLT_PLH_PJ", "TUBEL_BEASISWA", "PENUGASAN")

SPECIAL_FINAL_COLUMNS: tuple[ColumnSpec, ...] = (
    ColumnSpec(name="periode", label="Periode", kind="text", required=True, width=12,
               note="Format YYYY-MM.", example="2026-11"),
    ColumnSpec(name="unit_id", label="Unit ID", kind="text", required=True, width=16,
               note="Kode OPD pembayar.", example="DINKES"),
    ColumnSpec(name="kategori", label="Kategori", kind="choice", required=True, width=20,
               note="PLT_PLH_PJ | TUBEL_BEASISWA | PENUGASAN.", example="PLT_PLH_PJ",
               choices=KATEGORI_FINAL_CHOICES),
    ColumnSpec(name="nip", label="NIP", kind="text", required=True, width=22,
               note="NIP ASN.", example="198501012010011001"),
    ColumnSpec(name="nama", label="Nama", kind="text", required=True, width=30,
               note="Nama lengkap ASN.", example="Ahmad Fauzi (CONTOH)"),
    ColumnSpec(name="jabatan_definitif", label="Jabatan Definitif", kind="text",
               required=False, width=28, note="Jabatan definitif.", example="Analis"),
    ColumnSpec(name="jabatan_dirangkap", label="Jabatan Dirangkap", kind="text",
               required=False, width=28, note="Jabatan yang dirangkap.", example="Kepala Bidang"),
    ColumnSpec(name="tgl_mulai", label="Tanggal Mulai", kind="date", required=False, width=14,
               note="YYYY-MM-DD.", example="2026-11-01"),
    ColumnSpec(name="tgl_selesai", label="Tanggal Selesai", kind="date", required=False, width=14,
               note="YYYY-MM-DD.", example="2026-12-31"),
    ColumnSpec(name="tpp_bk", label="TPP Beban Kerja", kind="decimal", required=False, width=18,
               note="Nominal Beban Kerja.", example=1000000, number_format="#,##0.00"),
    ColumnSpec(name="tpp_pk", label="TPP Prestasi Kerja", kind="decimal", required=False, width=18,
               note="Nominal Prestasi Kerja.", example=900000, number_format="#,##0.00"),
    ColumnSpec(name="tpp_kk", label="TPP Kondisi Kerja", kind="decimal", required=False, width=18,
               note="Nominal Kondisi Kerja.", example=800000, number_format="#,##0.00"),
    ColumnSpec(name="tpp_kp", label="TPP Kelangkaan Profesi", kind="decimal", required=False,
               width=20, note="Nominal Kelangkaan Profesi.", example=700000,
               number_format="#,##0.00"),
    ColumnSpec(name="pot_nrb", label="Potongan NRB", kind="decimal", required=False, width=16,
               note="Nominal potongan NRB.", example=100000, number_format="#,##0.00"),
    ColumnSpec(name="tarif_pph_final", label="Tarif PPh Final (%)", kind="decimal",
               required=False, width=20,
               note="0–100; kosong = default kategori (PLT_PLH_PJ 20%).", example="20.00"),
    ColumnSpec(name="nomor_rekening", label="Nomor Rekening", kind="text", required=False,
               width=20, note="Nomor rekening bank.", example="1023045678"),
    ColumnSpec(name="npwp", label="NPWP", kind="text", required=False, width=22,
               note="NPWP (opsional).", example="09.123.456.7-503.000"),
)

SPECIAL_FINAL_EXAMPLE_ROWS: tuple[tuple[Any, ...], ...] = (
    ("2026-11", "DINKES", "PLT_PLH_PJ", "198501012010011001", "Ahmad Fauzi (CONTOH)",
     "Analis", "Kepala Bidang", "2026-11-01", "2026-12-31",
     1000000, 900000, 800000, 700000, 100000, "20.00", "1023045678",
     "09.123.456.7-503.000"),
)


def _write_special_final_guide(worksheet: Worksheet) -> None:
    """Panduan pengisian template PPh Final."""
    worksheet.column_dimensions["A"].width = 4
    worksheet.column_dimensions["B"].width = 110
    lines: list[tuple[str, bool]] = [
        ("TEMPLATE MASTER KHUSUS PPh 21 FINAL (master_special_final_tpp)", True),
        ("e-TPP ASN Pemerintah Kota Salatiga", False),
        ("", False),
        ("CARA PENGISIAN", True),
        ("1. Isi data pada sheet 'master_special_final_tpp' (baris 1 = header, JANGAN diubah).", False),
        ("2. Baris 2 adalah CONTOH - hapus atau timpa dengan data resmi.", False),
        ("3. PPh Final dihitung otomatis: Tarif% x TPP Kriteria; TPP Diterima = Kriteria - NRB - PPh Final.", False),
        ("4. Kategori: PLT_PLH_PJ (default 20%), TUBEL_BEASISWA, PENUGASAN.", False),
        ("5. TUBEL_BEASISWA: bila seluruh TPP kriteria nol, sistem memakai 50% Basic Kelas 7.", False),
        ("", False),
        ("CATATAN", True),
        ("- Tanggal format YYYY-MM-DD.", False),
        ("- Nominal angka murni tanpa Rp/titik.", False),
        ("- Satu NIP hanya satu baris per kategori per periode/OPD.", False),
    ]
    for row_index, (text, is_heading) in enumerate(lines, start=1):
        cell = worksheet.cell(row=row_index, column=2, value=text)
        cell.font = (
            GUIDE_TITLE_FONT
            if row_index == 1
            else (GUIDE_HEADING_FONT if is_heading else BODY_FONT)
        )


def generate_special_final_template(output_dir: Path | str) -> Path:
    """Buat file template PPh Final."""
    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / SPECIAL_FINAL_TEMPLATE_FILENAME

    workbook = Workbook()
    data_sheet = workbook.active
    data_sheet.title = SHEET_SPECIAL_FINAL
    _write_data_sheet(data_sheet, SPECIAL_FINAL_COLUMNS, SPECIAL_FINAL_EXAMPLE_ROWS)
    _write_special_final_guide(workbook.create_sheet(SHEET_GUIDE))

    workbook.properties.title = "Template Master Khusus PPh 21 Final"
    workbook.properties.creator = "Teguh Prasetyo"

    workbook.save(target)
    logger.info("Template PPh Final dibuat: %s", target)

    return target


def read_special_final_rows(
    source: Path | str | bytes,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    """Baca & validasi template PPh Final."""
    workbook = (
        load_workbook(BytesIO(source), data_only=True, read_only=False)
        if isinstance(source, bytes)
        else load_workbook(Path(source), data_only=True, read_only=False)
    )

    if SHEET_SPECIAL_FINAL not in workbook.sheetnames:
        raise ValueError(f"Sheet '{SHEET_SPECIAL_FINAL}' tidak ditemukan pada berkas.")

    worksheet = workbook[SHEET_SPECIAL_FINAL]
    errors: list[RowValidationError] = []
    expected_headers = [column.label for column in SPECIAL_FINAL_COLUMNS]
    actual_headers = [
        worksheet.cell(row=1, column=index).value
        for index in range(1, len(SPECIAL_FINAL_COLUMNS) + 1)
    ]

    if [str(header).strip() if header is not None else "" for header in actual_headers] != (
        expected_headers
    ):
        raise ValueError(
            "Header tidak sesuai template PPh Final. Kolom yang diharapkan: "
            + ", ".join(expected_headers),
        )

    rows: list[dict[str, Any]] = []

    for row_index in range(2, worksheet.max_row + 1):
        values = [
            worksheet.cell(row=row_index, column=index).value
            for index in range(1, len(SPECIAL_FINAL_COLUMNS) + 1)
        ]

        if all(_empty(value) for value in values):
            continue

        record: dict[str, Any] = {}
        row_has_error = False

        for column, raw_value in zip(SPECIAL_FINAL_COLUMNS, values, strict=True):
            try:
                if _empty(raw_value):
                    if column.required:
                        raise ValueError("wajib diisi")
                    record[column.name] = None
                    continue

                if column.kind == "int":
                    parsed_int = _to_int(raw_value)
                    if column.min_value and parsed_int < int(column.min_value):
                        raise ValueError(f"minimal {column.min_value}")
                    if column.max_value and parsed_int > int(column.max_value):
                        raise ValueError(f"maksimal {column.max_value}")
                    record[column.name] = parsed_int
                elif column.kind == "decimal":
                    parsed_decimal = _to_decimal(raw_value)
                    if parsed_decimal < 0:
                        raise ValueError("tidak boleh negatif")
                    record[column.name] = parsed_decimal
                elif column.kind == "date":
                    record[column.name] = _to_date(raw_value)
                elif column.kind == "choice":
                    text = str(raw_value).strip().upper()
                    if column.choices and text not in column.choices:
                        raise ValueError(f"harus salah satu dari: {', '.join(column.choices)}")
                    record[column.name] = text
                else:
                    record[column.name] = str(raw_value).strip()
            except (ValueError, InvalidOperation) as exc:
                row_has_error = True
                errors.append(
                    RowValidationError(row=row_index, column=column.label, message=str(exc)),
                )

        if not row_has_error:
            rows.append(record)

    return rows, errors
