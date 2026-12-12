"""Template & parser Master Besaran TPP bulanan — tiga form jenis jabatan.

Satu tabel database (`master_tpp_besaran`), tetapi **tiga form/template
terpisah** mengikuti struktur data sumber:

- STRUKTURAL  : identitas `induk_id` + `unit_id`; `jabatan_id = unit_id`
                (satu unit dijabat satu pejabat struktural).
- FUNGSIONAL  : identitas `induk_id` + `unit_id` + `jabatan_id`.
- PELAKSANA   : identitas `induk_id` + `unit_id` + `jabatan_id`.

Kolom `nama_unit` & `nama_jabatan` bersifat deskriptif (dipakai UI untuk
verifikasi) dan tersimpan pada baris besaran.

Berkas `.csv` (pemisah `;` atau `,`) juga diterima dengan alias kolom
data sumber (`opd_id`, `kode_opd`, `beban_kerja_tambahan`, dst.).
"""

from __future__ import annotations

import csv
import logging
import re
from decimal import Decimal, InvalidOperation
from io import BytesIO, StringIO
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
    _write_data_sheet,
)

logger = logging.getLogger(__name__)

JENIS_JABATAN_CHOICES: tuple[str, ...] = ("STRUKTURAL", "FUNGSIONAL", "PELAKSANA")

JENIS_LABEL: dict[str, str] = {
    "STRUKTURAL": "Struktural",
    "FUNGSIONAL": "Fungsional",
    "PELAKSANA": "Pelaksana",
}

TEMPLATE_FILENAMES: dict[str, str] = {
    "STRUKTURAL": "master_tpp_besaran_struktural_template.xlsx",
    "FUNGSIONAL": "master_tpp_besaran_fungsional_template.xlsx",
    "PELAKSANA": "master_tpp_besaran_pelaksana_template.xlsx",
}

SHEET_NAMES: dict[str, str] = {
    "STRUKTURAL": "besaran_struktural",
    "FUNGSIONAL": "besaran_fungsional",
    "PELAKSANA": "besaran_pelaksana",
}

# Nama sheet lama (dipertahankan agar importer versi sebelumnya tetap jelas).
SHEET_BESARAN = "master_tpp_besaran"
BESARAN_TEMPLATE_FILENAME = TEMPLATE_FILENAMES["STRUKTURAL"]

NOMINAL_KEYS: tuple[str, ...] = (
    "beban_kerja",
    "prestasi_kerja",
    "kondisi_kerja",
    "kelangkaan_profesi",
    "tambahan_beban_kerja",
    "tambahan_prestasi_kerja",
    "tambahan_kondisi_kerja",
    "tambahan_kelangkaan_profesi",
)

NOMINAL_LABELS: dict[str, str] = {
    "beban_kerja": "Beban Kerja",
    "prestasi_kerja": "Prestasi Kerja",
    "kondisi_kerja": "Kondisi Kerja",
    "kelangkaan_profesi": "Kelangkaan Profesi",
    "tambahan_beban_kerja": "Tambahan Beban Kerja",
    "tambahan_prestasi_kerja": "Tambahan Prestasi Kerja",
    "tambahan_kondisi_kerja": "Tambahan Kondisi Kerja",
    "tambahan_kelangkaan_profesi": "Tambahan Kelangkaan Profesi",
}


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


def _identity_columns(jenis_jabatan: str) -> tuple[ColumnSpec, ...]:
    """Kolom identitas sesuai form jenis jabatan."""
    columns: list[ColumnSpec] = [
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
            name="induk_id",
            label="Induk ID",
            kind="text",
            required=True,
            width=14,
            note="Kode induk/OPD (mis. 117 = Dinas Kebudayaan dan Pariwisata).",
            example="117",
        ),
        ColumnSpec(
            name="unit_id",
            label="Unit ID",
            kind="text",
            required=True,
            width=14,
            note=(
                "Kode unit posisi (mis. 120 = Subbagian Umum). "
                "Untuk STRUKTURAL, Jabatan ID otomatis sama dengan Unit ID."
            ),
            example="120" if jenis_jabatan == "STRUKTURAL" else "117",
        ),
    ]

    if jenis_jabatan != "STRUKTURAL":
        columns.append(
            ColumnSpec(
                name="jabatan_id",
                label="Jabatan ID",
                kind="text",
                required=True,
                width=20,
                note="Kode jabatan pada data penerima TPP (raw_payload.kode_jabatan).",
                example="JF-ANALIS-MUDA",
            ),
        )

    columns.extend(
        [
            ColumnSpec(
                name="nama_unit",
                label="Nama Unit",
                kind="text",
                required=False,
                width=38,
                note="Nama unit posisi (deskriptif, dipakai verifikasi di layar).",
                example=(
                    "Subbagian Umum dan Kepegawaian"
                    if jenis_jabatan == "STRUKTURAL"
                    else "Dinas Kebudayaan dan Pariwisata"
                ),
            ),
            ColumnSpec(
                name="nama_jabatan",
                label="Nama Jabatan",
                kind="text",
                required=False,
                width=44,
                note=(
                    "Nama jabatan sesuai data penerima TPP. "
                    "Dipakai sebagai kunci cadangan saat pencocokan besaran."
                ),
                example=(
                    "Kepala Subbagian Umum dan Kepegawaian"
                    if jenis_jabatan == "STRUKTURAL"
                    else "Analis Kebijakan Ahli Muda"
                ),
            ),
        ],
    )

    return tuple(columns)


def besaran_columns(jenis_jabatan: str) -> tuple[ColumnSpec, ...]:
    """Spesifikasi kolom template untuk satu jenis jabatan."""
    jenis = jenis_jabatan.strip().upper()

    if jenis not in JENIS_JABATAN_CHOICES:
        raise ValueError(f"Jenis jabatan tidak dikenal: {jenis_jabatan}")

    return (
        *_identity_columns(jenis),
        *(
            _money(
                name,
                NOMINAL_LABELS[name],
                example,
                f"Nominal {NOMINAL_LABELS[name]}.",
            )
            for name, example in zip(
                NOMINAL_KEYS,
                (0, 0, 0, 0, 0, 0, 0, 0),
                strict=True,
            )
        ),
    )


BESARAN_COLUMNS: dict[str, tuple[ColumnSpec, ...]] = {
    jenis: besaran_columns(jenis) for jenis in JENIS_JABATAN_CHOICES
}


def _example_rows(jenis_jabatan: str) -> tuple[tuple[Any, ...], ...]:
    """Dua baris contoh sesuai jenis jabatan."""
    if jenis_jabatan == "STRUKTURAL":
        return (
            (
                "2026-12",
                "117",
                "117",
                "Dinas Kebudayaan dan Pariwisata",
                "Kepala Dinas Kebudayaan dan Pariwisata",
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
            ),
            (
                "2026-12",
                "117",
                "120",
                "Subbagian Umum dan Kepegawaian",
                "Kepala Subbagian Umum dan Kepegawaian",
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
            ),
        )

    return (
        (
            "2026-12",
            "117",
            "117",
            "JF-ANALIS-MUDA",
            "Dinas Kebudayaan dan Pariwisata",
            "Analis Kebijakan Ahli Muda",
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
            "117",
            "117",
            "PELAKSANA-ADMIN",
            "Dinas Kebudayaan dan Pariwisata",
            "Pengelola Administrasi Umum",
            2000000,
            1500000,
            1000000,
            500000,
            0,
            0,
            0,
            0,
        ),
    )


def _write_guide(worksheet: Worksheet, jenis_jabatan: str) -> None:
    jenis_label = JENIS_LABEL[jenis_jabatan]
    worksheet.column_dimensions["A"].width = 4
    worksheet.column_dimensions["B"].width = 118
    lines: list[tuple[str, bool]] = [
        (f"TEMPLATE MASTER BESARAN TPP — {jenis_label.upper()}", True),
        ("Sumber nominal: SK Wali Kota Salatiga No. 800.1.12/491/2025", False),
        ("", False),
        ("CARA PENGISIAN", True),
        (f"1. Isi sheet '{SHEET_NAMES[jenis_jabatan]}' (baris 1 header, JANGAN diubah).", False),
        ("2. Baris 2–3 adalah CONTOH — hapus/timpa dengan data resmi.", False),
        (
            "3. Satu baris = kombinasi unik Periode + Induk ID + Unit ID + "
            "Jabatan ID + jenis jabatan.",
            False,
        ),
        ("4. Baris dengan kunci sama akan DIPERBARUI (upsert), bukan diduplikasi.", False),
        ("5. Nominal angka murni tanpa Rp/titik; kosong = 0.", False),
        ("", False),
        ("CATATAN", True),
    ]

    if jenis_jabatan == "STRUKTURAL":
        lines.extend(
            [
                ("- Jabatan ID otomatis = Unit ID (satu unit satu pejabat struktural).", False),
                ("- Nama Unit/Nama Jabatan diisi agar baris mudah diverifikasi di layar.", False),
                ("- Baris import juga mengisi Master Unit (hierarki induk → unit).", False),
            ],
        )
    else:
        lines.extend(
            [
                ("- Jabatan ID wajib unik per (periode, induk, unit) untuk jenis ini.", False),
                ("- Nama Jabatan dipakai sebagai kunci cadangan saat pencocokan penerima.", False),
                ("- Baris import juga mengisi Master Unit (hierarki induk → unit).", False),
            ],
        )

    lines.append(("- Lanjutkan Generate Data + Proses Hitung setelah semua OPD terisi.", False))

    for row_index, (text, is_heading) in enumerate(lines, start=1):
        cell = worksheet.cell(row=row_index, column=2, value=text)
        cell.font = (
            GUIDE_TITLE_FONT
            if row_index == 1
            else (GUIDE_HEADING_FONT if is_heading else BODY_FONT)
        )


def generate_besaran_template(
    output_dir: Path | str,
    jenis_jabatan: str = "STRUKTURAL",
) -> Path:
    """Buat file template `.xlsx` Master Besaran TPP untuk satu jenis jabatan."""
    jenis = jenis_jabatan.strip().upper()

    if jenis not in JENIS_JABATAN_CHOICES:
        raise ValueError(f"Jenis jabatan tidak dikenal: {jenis_jabatan}")

    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / TEMPLATE_FILENAMES[jenis]

    workbook = Workbook()
    data_sheet = workbook.active
    data_sheet.title = SHEET_NAMES[jenis]
    _write_data_sheet(data_sheet, BESARAN_COLUMNS[jenis], _example_rows(jenis))
    _write_guide(workbook.create_sheet(SHEET_GUIDE), jenis)

    workbook.properties.title = f"Template Master Besaran TPP {JENIS_LABEL[jenis]}"
    workbook.properties.creator = "Teguh Prasetyo"
    workbook.save(target)

    logger.info("Template Besaran TPP %s dibuat: %s", jenis, target)

    return target


# ======================================================================
# Parser
# ======================================================================
_HEADER_ALIASES: dict[str, str] = {
    "periode": "periode",
    "period": "periode",
    "bulan": "periode",
    "opd_id": "induk_id",
    "kode_opd": "induk_id",
    "induk": "induk_id",
    "induk_id": "induk_id",
    "parent_id": "induk_id",
    "unit_id": "unit_id",
    "kode_unit": "unit_id",
    "unit": "unit_id",
    "jabatan_id": "jabatan_id",
    "kode_jabatan": "jabatan_id",
    "jabatan": "jabatan_id",
    "nama_unit": "nama_unit",
    "unit_name": "nama_unit",
    "nama_jabatan": "nama_jabatan",
    "jabatan_name": "nama_jabatan",
    "jenis_jabatan": "jenis_jabatan",
    "jenis": "jenis_jabatan",
    "beban_kerja": "beban_kerja",
    "prestasi_kerja": "prestasi_kerja",
    "kondisi_kerja": "kondisi_kerja",
    "kelangkaan_profesi": "kelangkaan_profesi",
    "tambahan_beban_kerja": "tambahan_beban_kerja",
    "tambahan_prestasi_kerja": "tambahan_prestasi_kerja",
    "tambahan_kondisi_kerja": "tambahan_kondisi_kerja",
    "tambahan_kelangkaan_profesi": "tambahan_kelangkaan_profesi",
    "beban_kerja_tambahan": "tambahan_beban_kerja",
    "prestasi_kerja_tambahan": "tambahan_prestasi_kerja",
    "kondisi_kerja_tambahan": "tambahan_kondisi_kerja",
    "kelangkaan_profesi_tambahan": "tambahan_kelangkaan_profesi",
    "tambahan_beban": "tambahan_beban_kerja",
    "tambahan_prestasi": "tambahan_prestasi_kerja",
    "tambahan_kondisi": "tambahan_kondisi_kerja",
    "tambahan_kelangkaan": "tambahan_kelangkaan_profesi",
}

_PERIODE_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_THOUSANDS_RE = re.compile(r"^\d{1,3}(\.\d{3})+$")


def _normalize_header(value: Any) -> str:
    text = str(value or "").strip().lower()

    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def _parse_decimal(raw_value: Any) -> Decimal:
    """Parse nominal (menerima `0`, `3.600.000`, `3600000.00`, `Rp`)."""
    if isinstance(raw_value, bool):
        raise ValueError("tipe boolean tidak valid untuk nominal")

    if isinstance(raw_value, int | float):
        return Decimal(str(raw_value))

    text = str(raw_value).strip()
    text = text.replace("Rp", "").replace("rp", "").replace(" ", "")

    if not text:
        return Decimal("0")

    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif _THOUSANDS_RE.match(text):
        text = text.replace(".", "")
    elif "," in text:
        text = text.replace(",", ".")

    return Decimal(text)


def _is_csv(source: Path | str | bytes) -> bool:
    if isinstance(source, bytes):
        return not source.startswith(b"PK\x03\x04")

    return Path(source).suffix.lower() in {".csv", ".txt"}


def _decode_csv_text(source: Path | str | bytes) -> str:
    if isinstance(source, bytes):
        return source.decode("utf-8-sig")

    return Path(source).read_text(encoding="utf-8-sig")


def _sniff_delimiter(sample: str) -> str:
    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    semicolons = first_line.count(";")
    commas = first_line.count(",")

    return ";" if semicolons >= commas else ","


def _build_record(
    *,
    periode: Any,
    induk_id: Any,
    unit_id: Any,
    jabatan_id: Any,
    nama_unit: Any,
    nama_jabatan: Any,
    nominals: dict[str, Any],
    jenis_jabatan: str,
) -> dict[str, Any]:
    """Validasi & bentuk satu baris besaran (canonical keys)."""
    errors: list[tuple[str, str]] = []

    def clean_code(field: str, value: Any) -> str:
        text = str(value or "").strip().upper()

        if not text:
            errors.append((field, "wajib diisi"))

        return text

    periode_text = str(periode or "").strip()

    if not _PERIODE_RE.match(periode_text):
        errors.append(("Periode", "harus berformat YYYY-MM (bulan 01–12)"))

    induk = clean_code("Induk ID", induk_id)
    unit = clean_code("Unit ID", unit_id)

    if jenis_jabatan == "STRUKTURAL":
        jabatan = unit
        provided_jabatan = str(jabatan_id or "").strip().upper()

        if provided_jabatan and unit and provided_jabatan != unit:
            errors.append(
                ("Jabatan ID", "untuk STRUKTURAL harus sama dengan Unit ID"),
            )
    else:
        jabatan = clean_code("Jabatan ID", jabatan_id)

    parsed_nominals: dict[str, Decimal] = {}

    for name in NOMINAL_KEYS:
        raw_value = nominals.get(name)

        if _empty(raw_value):
            parsed_nominals[name] = Decimal("0")
            continue

        try:
            parsed = _parse_decimal(raw_value)

            if parsed < 0:
                raise ValueError("tidak boleh negatif")

            parsed_nominals[name] = parsed
        except (ValueError, InvalidOperation) as exc:
            errors.append((NOMINAL_LABELS[name], str(exc)))

    if errors:
        return {"__errors__": errors}

    return {
        "periode": periode_text,
        "induk_id": induk,
        "unit_id": unit,
        "jabatan_id": jabatan,
        "jenis_jabatan": jenis_jabatan,
        "nama_unit": str(nama_unit or "").strip() or None,
        "nama_jabatan": str(nama_jabatan or "").strip() or None,
        **parsed_nominals,
    }


def _read_xlsx_rows(
    content: bytes,
    *,
    jenis_jabatan: str,
    columns: tuple[ColumnSpec, ...],
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    workbook = load_workbook(BytesIO(content), data_only=True, read_only=False)
    sheet_name = SHEET_NAMES[jenis_jabatan]

    if sheet_name not in workbook.sheetnames:
        # Fallback: sheet lama/netral.
        if SHEET_BESARAN in workbook.sheetnames:
            sheet_name = SHEET_BESARAN
        else:
            raise ValueError(
                f"Sheet '{SHEET_NAMES[jenis_jabatan]}' tidak ditemukan pada berkas.",
            )

    worksheet = workbook[sheet_name]
    expected_headers = [column.label for column in columns]
    actual_headers = [
        str(worksheet.cell(row=1, column=index).value or "").strip()
        for index in range(1, len(columns) + 1)
    ]

    if actual_headers != expected_headers:
        raise ValueError(
            f"Header tidak sesuai template Besaran TPP {JENIS_LABEL[jenis_jabatan]}. "
            "Kolom yang diharapkan: " + ", ".join(expected_headers),
        )

    rows: list[dict[str, Any]] = []
    errors: list[RowValidationError] = []

    for row_index in range(2, worksheet.max_row + 1):
        values = [
            worksheet.cell(row=row_index, column=index).value
            for index in range(1, len(columns) + 1)
        ]

        if all(_empty(value) for value in values):
            continue

        record = dict(zip([column.name for column in columns], values, strict=True))
        parsed = _build_record(
            periode=record.get("periode"),
            induk_id=record.get("induk_id"),
            unit_id=record.get("unit_id"),
            jabatan_id=record.get("jabatan_id"),
            nama_unit=record.get("nama_unit"),
            nama_jabatan=record.get("nama_jabatan"),
            nominals={name: record.get(name) for name in NOMINAL_KEYS},
            jenis_jabatan=jenis_jabatan,
        )

        if "__errors__" in parsed:
            errors.extend(
                RowValidationError(row=row_index, column=column, message=message)
                for column, message in parsed["__errors__"]
            )
            continue

        rows.append(parsed)

    return rows, errors


def _read_csv_rows(
    text: str,
    *,
    jenis_jabatan: str,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    delimiter = _sniff_delimiter(text)
    reader = csv.reader(StringIO(text), delimiter=delimiter)
    header = next(reader, None)

    if not header:
        raise ValueError("Berkas CSV kosong atau tanpa header.")

    mapping: dict[int, str] = {}

    for index, raw_header in enumerate(header):
        alias = _normalize_header(raw_header)
        canonical = _HEADER_ALIASES.get(alias)

        if canonical:
            mapping[index] = canonical

    unknown = [
        header[index]
        for index in range(len(header))
        if index not in mapping and str(header[index]).strip()
    ]

    required = {"periode", "induk_id", "unit_id"}

    if jenis_jabatan != "STRUKTURAL":
        required.add("jabatan_id")

    missing = required - set(mapping.values())

    if missing:
        raise ValueError(
            "Kolom wajib tidak ditemukan pada CSV: " + ", ".join(sorted(missing)),
        )

    if unknown:
        logger.warning("Kolom CSV tidak dikenal diabaikan: %s", ", ".join(unknown))

    rows: list[dict[str, Any]] = []
    errors: list[RowValidationError] = []

    for row_index, values in enumerate(reader, start=2):
        if not any(str(value).strip() for value in values):
            continue

        record: dict[str, Any] = {}

        for index, value in enumerate(values):
            key = mapping.get(index)

            if key:
                record[key] = value

        file_jenis = str(record.get("jenis_jabatan") or "").strip().upper()

        if file_jenis and file_jenis != jenis_jabatan:
            errors.append(
                RowValidationError(
                    row=row_index,
                    column="Jenis Jabatan",
                    message=(
                        f"baris berjenis {file_jenis} tidak boleh diimpor lewat form "
                        f"{JENIS_LABEL[jenis_jabatan]}"
                    ),
                ),
            )
            continue

        parsed = _build_record(
            periode=record.get("periode"),
            induk_id=record.get("induk_id"),
            unit_id=record.get("unit_id"),
            jabatan_id=record.get("jabatan_id"),
            nama_unit=record.get("nama_unit"),
            nama_jabatan=record.get("nama_jabatan"),
            nominals={name: record.get(name) for name in NOMINAL_KEYS},
            jenis_jabatan=jenis_jabatan,
        )

        if "__errors__" in parsed:
            errors.extend(
                RowValidationError(row=row_index, column=column, message=message)
                for column, message in parsed["__errors__"]
            )
            continue

        rows.append(parsed)

    return rows, errors


def read_besaran_rows(
    source: Path | str | bytes,
    *,
    jenis_jabatan: str,
    filename: str | None = None,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    """Baca & validasi berkas Master Besaran TPP (`.xlsx` atau `.csv`).

    Args:
        source: path, teks, atau bytes berkas.
        jenis_jabatan: jenis form yang dipilih (STRUKTURAL/FUNGSIONAL/PELAKSANA).
        filename: nama berkas asal (dipakai mendeteksi `.csv` saat `source` bytes).
    """
    jenis = jenis_jabatan.strip().upper()

    if jenis not in JENIS_JABATAN_CHOICES:
        raise ValueError(f"Jenis jabatan tidak dikenal: {jenis_jabatan}")

    is_csv = _is_csv(source) or (
        filename is not None and Path(filename).suffix.lower() in {".csv", ".txt"}
    )

    if is_csv:
        return _read_csv_rows(_decode_csv_text(source), jenis_jabatan=jenis)

    content = source if isinstance(source, bytes) else Path(source).read_bytes()

    return _read_xlsx_rows(
        content,
        jenis_jabatan=jenis,
        columns=BESARAN_COLUMNS[jenis],
    )
