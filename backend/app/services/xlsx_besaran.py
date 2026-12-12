"""Template Excel Master Besaran TPP bulanan (siap isi nominal SK 491/2025).

Kolom mengikuti `master_tpp_besaran`:
periode, kode_opd, kode_unit, kode_jabatan, jenis_jabatan, 4 komponen
reguler, dan 4 komponen tambahan.
"""

from __future__ import annotations

import logging
from decimal import InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.services.xlsx_templates import (
    BODY_FONT,
    GUIDE_HEADING_FONT,
    GUIDE_TITLE_FONT,
    SHEET_GUIDE,
    ColumnSpec,
    RowValidationError,
    _empty,
    _to_decimal,
    _write_data_sheet,
)

logger = logging.getLogger(__name__)

BESARAN_TEMPLATE_FILENAME = "master_tpp_besaran_template.xlsx"
SHEET_BESARAN = "master_tpp_besaran"
JENIS_JABATAN_CHOICES = ("STRUKTURAL", "FUNGSIONAL", "PELAKSANA")


def _money(name: str, label: str, example: int, note: str) -> ColumnSpec:
    return ColumnSpec(
        name=name,
        label=label,
        kind="decimal",
        required=False,
        width=16,
        note=note,
        example=example,
        number_format="#,##0.00",
    )


BESARAN_COLUMNS: tuple[ColumnSpec, ...] = (
    ColumnSpec(
        name="periode",
        label="Periode",
        kind="text",
        required=True,
        width=12,
        note="Format YYYY-MM (bulan 01–12).",
        example="2026-12",
    ),
    ColumnSpec(
        name="kode_opd",
        label="Kode OPD",
        kind="text",
        required=True,
        width=18,
        note="Kode OPD pemilik besaran.",
        example="DINKES",
    ),
    ColumnSpec(
        name="kode_unit",
        label="Kode Unit",
        kind="text",
        required=True,
        width=18,
        note="Kode unit kerja (biasanya sama dengan kode OPD).",
        example="DINKES",
    ),
    ColumnSpec(
        name="kode_jabatan",
        label="Kode Jabatan",
        kind="text",
        required=True,
        width=20,
        note="Kode jabatan pada data penerima TPP (raw_payload.kode_jabatan).",
        example="JAB-ANALIS",
    ),
    ColumnSpec(
        name="jenis_jabatan",
        label="Jenis Jabatan",
        kind="choice",
        required=True,
        width=16,
        note="STRUKTURAL | FUNGSIONAL | PELAKSANA.",
        example="PELAKSANA",
        choices=JENIS_JABATAN_CHOICES,
    ),
    _money("beban_kerja", "Beban Kerja", 3600000, "Nominal komponen Beban Kerja."),
    _money("prestasi_kerja", "Prestasi Kerja", 2700000, "Nominal Prestasi Kerja."),
    _money("kondisi_kerja", "Kondisi Kerja", 1800000, "Nominal Kondisi Kerja."),
    _money(
        "kelangkaan_profesi",
        "Kelangkaan Profesi",
        900000,
        "Nominal Kelangkaan Profesi.",
    ),
    _money("tambahan_beban_kerja", "Tambahan Beban Kerja", 0, "Komponen tambahan."),
    _money("tambahan_prestasi_kerja", "Tambahan Prestasi Kerja", 0, "Komponen tambahan."),
    _money("tambahan_kondisi_kerja", "Tambahan Kondisi Kerja", 0, "Komponen tambahan."),
    _money(
        "tambahan_kelangkaan_profesi",
        "Tambahan Kelangkaan Profesi",
        0,
        "Komponen tambahan.",
    ),
)

BESARAN_EXAMPLE_ROWS: tuple[tuple[Any, ...], ...] = (
    (
        "2026-12",
        "DINKES",
        "DINKES",
        "JAB-ANALIS",
        "PELAKSANA",
        3600000,
        2700000,
        1800000,
        900000,
        0,
        0,
        0,
        0,
    ),
    (
        "2026-12",
        "DINKES",
        "DINKES",
        "JAB-KEPALA",
        "STRUKTURAL",
        5000000,
        4000000,
        3000000,
        1500000,
        0,
        0,
        0,
        0,
    ),
)


def _write_guide(worksheet: Worksheet) -> None:
    worksheet.column_dimensions["A"].width = 4
    worksheet.column_dimensions["B"].width = 110
    lines: list[tuple[str, bool]] = [
        ("TEMPLATE MASTER BESARAN TPP (master_tpp_besaran)", True),
        ("Sumber nominal: SK Wali Kota Salatiga No. 800.1.12/491/2025 — Lampiran I/II/III", False),
        ("", False),
        ("CARA PENGISIAN", True),
        ("1. Isi sheet 'master_tpp_besaran' (baris 1 header, JANGAN diubah).", False),
        ("2. Baris 2–3 adalah CONTOH — hapus/timpa dengan data resmi.", False),
        ("3. Satu baris = kombinasi unik Periode + OPD + Unit + Kode Jabatan + Jenis.", False),
        ("4. Kode jabatan sama pada periode/OPD/unit akan DIPERBARUI (upsert).", False),
        ("5. Nominal angka murni tanpa Rp/titik; kosong = 0.", False),
        ("", False),
        ("CATATAN", True),
        ("- Besaran dipakai Calculation Engine; pastikan sesuai SK 491/2025.", False),
        ("- Lanjutkan Generate Data + Proses Hitung setelah semua OPD terisi.", False),
        ("- Kode jabatan harus sama dengan data penerima TPP (hasil Pull API).", False),
    ]

    for row_index, (text, is_heading) in enumerate(lines, start=1):
        cell = worksheet.cell(row=row_index, column=2, value=text)
        cell.font = (
            GUIDE_TITLE_FONT
            if row_index == 1
            else (GUIDE_HEADING_FONT if is_heading else BODY_FONT)
        )


def generate_besaran_template(output_dir: Path | str) -> Path:
    """Buat file template `.xlsx` Master Besaran TPP."""
    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / BESARAN_TEMPLATE_FILENAME

    workbook = Workbook()
    data_sheet = workbook.active
    data_sheet.title = SHEET_BESARAN
    _write_data_sheet(data_sheet, BESARAN_COLUMNS, BESARAN_EXAMPLE_ROWS)
    _write_guide(workbook.create_sheet(SHEET_GUIDE))

    workbook.properties.title = "Template Master Besaran TPP"
    workbook.properties.creator = "Teguh Prasetyo"
    workbook.save(target)

    logger.info("Template Besaran TPP dibuat: %s", target)

    return target


def read_besaran_rows(
    source: Path | str | bytes,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    """Baca & validasi template Besaran TPP."""
    workbook = (
        load_workbook(BytesIO(source), data_only=True, read_only=False)
        if isinstance(source, bytes)
        else load_workbook(Path(source), data_only=True, read_only=False)
    )

    if SHEET_BESARAN not in workbook.sheetnames:
        raise ValueError(f"Sheet '{SHEET_BESARAN}' tidak ditemukan pada berkas.")

    worksheet = workbook[SHEET_BESARAN]
    expected_headers = [column.label for column in BESARAN_COLUMNS]
    actual_headers = [
        worksheet.cell(row=1, column=index).value
        for index in range(1, len(BESARAN_COLUMNS) + 1)
    ]

    if [str(header).strip() if header is not None else "" for header in actual_headers] != (
        expected_headers
    ):
        raise ValueError(
            "Header tidak sesuai template Besaran TPP. Kolom yang diharapkan: "
            + ", ".join(expected_headers),
        )

    rows: list[dict[str, Any]] = []
    errors: list[RowValidationError] = []

    for row_index in range(2, worksheet.max_row + 1):
        values = [
            worksheet.cell(row=row_index, column=index).value
            for index in range(1, len(BESARAN_COLUMNS) + 1)
        ]

        if all(_empty(value) for value in values):
            continue

        record: dict[str, Any] = {}
        row_has_error = False

        for column, raw_value in zip(BESARAN_COLUMNS, values, strict=True):
            try:
                if _empty(raw_value):
                    if column.required:
                        raise ValueError("wajib diisi")

                    record[column.name] = (
                        "0" if column.kind == "decimal" else None
                    )
                    continue

                if column.kind == "decimal":
                    parsed = _to_decimal(raw_value)

                    if parsed < 0:
                        raise ValueError("tidak boleh negatif")

                    record[column.name] = parsed
                elif column.kind == "choice":
                    text = str(raw_value).strip().upper()

                    if column.choices and text not in column.choices:
                        raise ValueError(
                            f"harus salah satu dari: {', '.join(column.choices)}",
                        )

                    record[column.name] = text
                else:
                    record[column.name] = str(raw_value).strip().upper()
            except (ValueError, InvalidOperation) as exc:
                row_has_error = True
                errors.append(
                    RowValidationError(row=row_index, column=column.label, message=str(exc)),
                )

        if not row_has_error:
            rows.append(record)

    return rows, errors
