"""Importer generik Master Data bulanan (template â†’ validasi â†’ upsert).

Modul terdaftar pada `SPECS`:
`salaries`, `performance`, `leaves`, `disciplinary`, `nrb`, `period-flags`.

Setiap modul memakai template `.xlsx` dengan header tetap + baris contoh.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.master_data import (
    MasterDisciplinaryAction,
    MasterLeave,
    MasterNrb,
    MasterPerformanceScore,
    MasterPeriodFlag,
    MasterSalary,
)
from app.models.user import User
from app.services.xlsx_templates import (
    BODY_FONT,
    GUIDE_HEADING_FONT,
    GUIDE_TITLE_FONT,
    SHEET_GUIDE,
    ColumnSpec,
    RowValidationError,
    _empty,
    _to_date,
    _to_decimal,
    _to_int,
    _write_data_sheet,
)

logger = logging.getLogger(__name__)

TEMPLATE_SUFFIX = "_template.xlsx"

JENIS_CUTI_CHOICES = ("CT", "CS", "CAP", "CB", "CM", "CLTN")
FLAG_TYPE_CHOICES = (
    "KEPALA_PUSKESMAS",
    "KOORDINATOR_WILAYAH",
    "FUNGSIONAL_80PCT",
    "CPNS_PPPK_80PCT",
    "ASN_DIKECUALIKAN",
    "AKHIR_PERIODE_PAJAK",
)


@dataclass(frozen=True, slots=True)
class MasterImportSpec:
    """Definisi satu modul impor master bulanan."""

    module: str
    label: str
    model: type
    sheet_name: str
    key_fields: tuple[str, ...]
    columns: tuple[ColumnSpec, ...]
    example_rows: tuple[tuple[Any, ...], ...]

    @property
    def template_filename(self) -> str:
        return f"master_{self.module.replace('-', '_')}{TEMPLATE_SUFFIX}"


PERIODE_COLUMN = ColumnSpec(
    name="periode",
    label="Periode",
    kind="text",
    required=True,
    width=12,
    note="Format YYYY-MM (01â€“14).",
    example="2026-11",
)
NIP_COLUMN = ColumnSpec(
    name="nip",
    label="NIP",
    kind="text",
    required=True,
    width=22,
    note="NIP ASN.",
    example="198501012010011001",
)
NAMA_COLUMN = ColumnSpec(
    name="nama",
    label="Nama",
    kind="text",
    required=False,
    width=30,
    note="Nama lengkap ASN.",
    example="Ahmad Fauzi (CONTOH)",
)


def _money_column(name: str, label: str) -> ColumnSpec:
    return ColumnSpec(
        name=name,
        label=label,
        kind="decimal",
        required=False,
        width=16,
        note=f"Nominal {label} (Rupiah).",
        example=0,
        number_format="#,##0.00",
    )


_SALARY_COLUMNS: tuple[ColumnSpec, ...] = (
    PERIODE_COLUMN,
    NIP_COLUMN,
    _money_column("gaji_pokok", "Gaji Pokok"),
    _money_column("tj_istri", "Tunjangan Istri"),
    _money_column("tj_anak", "Tunjangan Anak"),
    _money_column("tj_struktural", "Tunjangan Struktural"),
    _money_column("tj_fungsional", "Tunjangan Fungsional"),
    _money_column("tj_pelaksana", "Tunjangan Pelaksana"),
    _money_column("gaji_bruto", "Gaji Bruto"),
    _money_column("biaya_jabatan", "Biaya Jabatan"),
    _money_column("iuran_pensiun", "Iuran Pensiun"),
    _money_column("pph21_gaji", "PPh 21 Gaji"),
    _money_column("bpjs_ppu_gaji", "BPJS PPU Gaji"),
)

_SPEC_LIST: tuple[MasterImportSpec, ...] = (
    MasterImportSpec(
        module="salaries",
        label="Gaji ASN",
        model=MasterSalary,
        sheet_name="master_salaries",
        key_fields=("periode", "nip"),
        columns=_SALARY_COLUMNS,
        example_rows=(
            (
                "2026-11",
                "198501012010011001",
                4000000,
                400000,
                200000,
                0,
                0,
                0,
                4600000,
                230000,
                184000,
                250000,
                46000,
            ),
        ),
    ),
    MasterImportSpec(
        module="performance",
        label="Nilai Kinerja",
        model=MasterPerformanceScore,
        sheet_name="master_performance_scores",
        key_fields=("periode", "nip"),
        columns=(
            PERIODE_COLUMN,
            NIP_COLUMN,
            NAMA_COLUMN,
            ColumnSpec(
                name="nilai_kinerja",
                label="Nilai Kinerja",
                kind="int",
                required=True,
                width=14,
                note="Nilai 1â€“5.",
                example=5,
                min_value="1",
                max_value="5",
                number_format="0",
            ),
        ),
        example_rows=(("2026-11", "198501012010011001", "Ahmad Fauzi (CONTOH)", 5),),
    ),
    MasterImportSpec(
        module="leaves",
        label="Cuti ASN",
        model=MasterLeave,
        sheet_name="master_leaves",
        key_fields=("periode", "nip", "jenis_cuti"),
        columns=(
            PERIODE_COLUMN,
            NIP_COLUMN,
            NAMA_COLUMN,
            ColumnSpec(
                name="jenis_cuti",
                label="Jenis Cuti",
                kind="choice",
                required=True,
                width=14,
                note="CT | CS | CAP | CB | CM | CLTN.",
                example="CT",
                choices=JENIS_CUTI_CHOICES,
            ),
        ),
        example_rows=(("2026-11", "198501012010011001", "Ahmad Fauzi (CONTOH)", "CT"),),
    ),
    MasterImportSpec(
        module="disciplinary",
        label="Hukuman Disiplin",
        model=MasterDisciplinaryAction,
        sheet_name="master_disciplinary_actions",
        key_fields=("periode", "nip"),
        columns=(
            PERIODE_COLUMN,
            NIP_COLUMN,
            NAMA_COLUMN,
            ColumnSpec(
                name="tingkat_hukuman",
                label="Tingkat Hukuman",
                kind="int",
                required=True,
                width=18,
                note="1=Ringan, 2=Sedang, 3=Berat.",
                example=1,
                min_value="1",
                max_value="3",
                number_format="0",
            ),
        ),
        example_rows=(("2026-11", "198501012010011001", "Ahmad Fauzi (CONTOH)", 1),),
    ),
    MasterImportSpec(
        module="nrb",
        label="Nilai Rataan Bulanan (NRB)",
        model=MasterNrb,
        sheet_name="master_nrb",
        key_fields=("periode", "nip"),
        columns=(
            PERIODE_COLUMN,
            NIP_COLUMN,
            NAMA_COLUMN,
            ColumnSpec(
                name="nilai_nrb",
                label="Nilai NRB (%)",
                kind="decimal",
                required=True,
                width=16,
                note="Persentase 0â€“100.",
                example=35.5,
                number_format="0.00",
            ),
        ),
        example_rows=(("2026-11", "198501012010011001", "Ahmad Fauzi (CONTOH)", 35.5),),
    ),
    MasterImportSpec(
        module="period-flags",
        label="Daftar Flag Khusus",
        model=MasterPeriodFlag,
        sheet_name="master_period_flags",
        key_fields=("periode", "flag_type", "nip"),
        columns=(
            PERIODE_COLUMN,
            ColumnSpec(
                name="flag_type",
                label="Tipe Flag",
                kind="choice",
                required=True,
                width=24,
                note="Salah satu flag khusus ASN.",
                example="ASN_DIKECUALIKAN",
                choices=FLAG_TYPE_CHOICES,
            ),
            NIP_COLUMN,
            NAMA_COLUMN,
        ),
        example_rows=(
            ("2026-11", "ASN_DIKECUALIKAN", "198501012010011001", "Ahmad Fauzi (CONTOH)"),
        ),
    ),
)

SPECS: dict[str, MasterImportSpec] = {spec.module: spec for spec in _SPEC_LIST}


def get_spec(module: str) -> MasterImportSpec:
    """Ambil spesifikasi modul impor (404 bila tidak dikenal)."""
    spec = SPECS.get(module.lower())

    if spec is None:
        raise NotFoundError(
            f"Modul import '{module}' tidak dikenal. Modul tersedia: {', '.join(sorted(SPECS))}.",
        )

    return spec


# ======================================================================
# Template
# ======================================================================
def _write_generic_guide(worksheet: Worksheet, spec: MasterImportSpec) -> None:
    worksheet.column_dimensions["A"].width = 4
    worksheet.column_dimensions["B"].width = 110
    lines: list[tuple[str, bool]] = [
        (f"TEMPLATE IMPORT â€” {spec.label.upper()}", True),
        ("e-TPP ASN Pemerintah Kota Salatiga", False),
        ("", False),
        ("CARA PENGISIAN", True),
        ("1. Isi data pada sheet data (baris 1 = header, JANGAN diubah).", False),
        ("2. Baris contoh wajib dihapus/ditimpa dengan data resmi.", False),
        ("3. Satu baris = satu kombinasi kunci unik (periode + NIP / flag).", False),
        ("4. Nominal angka murni tanpa Rp/titik; persentase 0â€“100.", False),
        ("", False),
        ("KOLOM", True),
    ]

    for column in spec.columns:
        requirement = "wajib" if column.required else "opsional"
        lines.append((f"- {column.label} ({column.name}) â€” {requirement}. {column.note}", False))

    for row_index, (text, is_heading) in enumerate(lines, start=1):
        cell = worksheet.cell(row=row_index, column=2, value=text)
        cell.font = (
            GUIDE_TITLE_FONT
            if row_index == 1
            else (GUIDE_HEADING_FONT if is_heading else BODY_FONT)
        )


def build_template(module: str, output_dir: Path | str) -> Path:
    """Buat file template `.xlsx` untuk satu modul impor."""
    spec = get_spec(module)
    directory = Path(output_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / spec.template_filename

    workbook = Workbook()
    data_sheet = workbook.active
    data_sheet.title = spec.sheet_name[:31]
    _write_data_sheet(data_sheet, spec.columns, spec.example_rows)
    _write_generic_guide(workbook.create_sheet(SHEET_GUIDE), spec)

    workbook.properties.title = f"Template Import â€” {spec.label}"
    workbook.properties.creator = "Teguh Prasetyo"
    workbook.save(target)

    return target


# ======================================================================
# Parser
# ======================================================================
def _parse_cell(column: ColumnSpec, raw_value: Any) -> Any:
    """Konversi satu sel sesuai tipe kolom."""
    if _empty(raw_value):
        if column.required:
            raise ValueError("wajib diisi")

        return None

    if column.kind == "int":
        parsed = _to_int(raw_value)

        if column.min_value and parsed < int(column.min_value):
            raise ValueError(f"minimal {column.min_value}")
        if column.max_value and parsed > int(column.max_value):
            raise ValueError(f"maksimal {column.max_value}")

        return parsed

    if column.kind == "decimal":
        parsed_decimal = _to_decimal(raw_value)

        if parsed_decimal < 0:
            raise ValueError("tidak boleh negatif")

        return parsed_decimal

    if column.kind == "date":
        return _to_date(raw_value)

    if column.kind == "choice":
        text = str(raw_value).strip().upper()

        if column.choices and text not in column.choices:
            raise ValueError(f"harus salah satu dari: {', '.join(column.choices)}")

        return text

    return str(raw_value).strip()


def read_rows(
    module: str,
    source: Path | str | bytes,
) -> tuple[list[dict[str, Any]], list[RowValidationError]]:
    """Baca & validasi file template modul impor."""
    spec = get_spec(module)
    workbook = (
        load_workbook(BytesIO(source), data_only=True, read_only=False)
        if isinstance(source, bytes)
        else load_workbook(Path(source), data_only=True, read_only=False)
    )

    if spec.sheet_name not in workbook.sheetnames:
        raise BadRequestError(f"Sheet '{spec.sheet_name}' tidak ditemukan pada berkas.")

    worksheet = workbook[spec.sheet_name]
    expected_headers = [column.label for column in spec.columns]
    actual_headers = [
        worksheet.cell(row=1, column=index).value
        for index in range(1, len(spec.columns) + 1)
    ]

    if [str(header).strip() if header is not None else "" for header in actual_headers] != (
        expected_headers
    ):
        raise BadRequestError(
            f"Header tidak sesuai template {spec.label}. Kolom yang diharapkan: "
            + ", ".join(expected_headers),
        )

    rows: list[dict[str, Any]] = []
    errors: list[RowValidationError] = []

    for row_index in range(2, worksheet.max_row + 1):
        values = [
            worksheet.cell(row=row_index, column=index).value
            for index in range(1, len(spec.columns) + 1)
        ]

        if all(_empty(value) for value in values):
            continue

        record: dict[str, Any] = {}
        row_has_error = False

        for column, raw_value in zip(spec.columns, values, strict=True):
            try:
                record[column.name] = _parse_cell(column, raw_value)
            except (ValueError, InvalidOperation) as exc:
                row_has_error = True
                errors.append(
                    RowValidationError(row=row_index, column=column.label, message=str(exc)),
                )

        if not row_has_error:
            rows.append(record)

    return rows, errors


# ======================================================================
# Upsert
# ======================================================================
def _model_values(spec: MasterImportSpec, row: dict[str, Any]) -> dict[str, Any]:
    """Ambil nilai yang merupakan kolom model (abaikan field tak dikenal)."""
    return {
        key: value
        for key, value in row.items()
        if value is not None and hasattr(spec.model, key)
    }


async def upsert_rows(
    db: AsyncSession,
    *,
    module: str,
    rows: Sequence[dict[str, Any]],
    actor: User,
) -> tuple[int, int]:
    """Upsert baris hasil import berdasarkan `key_fields` modul."""
    spec = get_spec(module)
    created = 0
    updated = 0

    for row in rows:
        filters = [getattr(spec.model, key) == row[key] for key in spec.key_fields]
        existing = (await db.execute(select(spec.model).where(*filters))).scalar_one_or_none()
        values = _model_values(spec, row)

        if existing is None:
            db.add(spec.model(**values))
            created += 1
        else:
            for key, value in values.items():
                if key not in spec.key_fields:
                    setattr(existing, key, value)
            updated += 1

    await db.flush()

    logger.info(
        "Import %s oleh %s: %s baru, %s diperbarui",
        module,
        actor.email,
        created,
        updated,
    )

    return created, updated
