"""Skema Master Besaran TPP bulanan (per induk/unit/jabatan)."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"
MAX_NOMINAL = Decimal("9999999999999.99")

JenisJabatanLiteral = Literal["STRUKTURAL", "FUNGSIONAL", "PELAKSANA"]

_WHITESPACE = re.compile(r"\s+")


def normalize_name(value: str | None) -> str | None:
    """Rapikan label (hapus spasi ganda di tepi/tengah) tanpa ubah kapitalisasi."""
    if value is None:
        return None

    cleaned = _WHITESPACE.sub(" ", value).strip()

    return cleaned or None


class TppBesaranBase(BaseModel):
    """Payload dasar besaran TPP (dipakai create & bulk)."""

    periode: str = Field(
        pattern=PERIODE_PATTERN,
        description="Periode bulanan `YYYY-MM` (01–12).",
    )
    induk_id: str = Field(min_length=1, max_length=50)
    unit_id: str = Field(min_length=1, max_length=50)
    jabatan_id: str = Field(min_length=1, max_length=50)
    jenis_jabatan: JenisJabatanLiteral

    nama_unit: str | None = Field(default=None, max_length=200)
    nama_jabatan: str | None = Field(default=None, max_length=200)

    # 4 komponen reguler.
    beban_kerja: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)
    prestasi_kerja: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)
    kondisi_kerja: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)
    kelangkaan_profesi: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)

    # 4 komponen tambahan.
    tambahan_beban_kerja: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)
    tambahan_prestasi_kerja: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)
    tambahan_kondisi_kerja: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)
    tambahan_kelangkaan_profesi: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_NOMINAL)

    @field_validator("induk_id", "unit_id", "jabatan_id")
    @classmethod
    def _normalize_code(cls, value: str) -> str:
        normalized = value.strip().upper()

        if not normalized:
            raise ValueError("Kode tidak boleh kosong.")

        return normalized

    @field_validator("nama_unit", "nama_jabatan")
    @classmethod
    def _normalize_label(cls, value: str | None) -> str | None:
        return normalize_name(value)


class TppBesaranCreate(TppBesaranBase):
    """Permintaan tambah satu baris besaran TPP."""


class TppBesaranUpdate(BaseModel):
    """Perubahan sebagian (semua field opsional)."""

    induk_id: str | None = Field(default=None, min_length=1, max_length=50)
    unit_id: str | None = Field(default=None, min_length=1, max_length=50)
    jabatan_id: str | None = Field(default=None, min_length=1, max_length=50)
    jenis_jabatan: JenisJabatanLiteral | None = None

    nama_unit: str | None = Field(default=None, max_length=200)
    nama_jabatan: str | None = Field(default=None, max_length=200)

    beban_kerja: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    prestasi_kerja: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    kondisi_kerja: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    kelangkaan_profesi: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    tambahan_beban_kerja: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    tambahan_prestasi_kerja: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    tambahan_kondisi_kerja: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)
    tambahan_kelangkaan_profesi: Decimal | None = Field(default=None, ge=0, le=MAX_NOMINAL)

    @field_validator("induk_id", "unit_id", "jabatan_id")
    @classmethod
    def _normalize_optional_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value else value

    @field_validator("nama_unit", "nama_jabatan")
    @classmethod
    def _normalize_optional_label(cls, value: str | None) -> str | None:
        return normalize_name(value)


class TppBesaranResponse(TppBesaranBase):
    """Representasi satu baris besaran TPP."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    total_reguler: Decimal
    total_tambahan: Decimal
    total_besaran: Decimal
    created_by: int | None = None
    updated_by: int | None = None
    created_at: datetime
    updated_at: datetime


class TppBesaranBulkItem(TppBesaranBase):
    """Item bulk upsert: `id` ada → update, tidak ada → create/upsert."""

    id: int | None = None


class TppBesaranBulkRequest(BaseModel):
    """Permintaan simpan massal (form inline edit)."""

    items: list[TppBesaranBulkItem] = Field(min_length=1, max_length=500)


class TppBesaranBulkResponse(BaseModel):
    """Ringkasan hasil simpan massal."""

    created: int
    updated: int
    items: list[TppBesaranResponse]


class TppBesaranSummaryRow(BaseModel):
    """Rekap nominal per jenis jabatan pada satu periode."""

    jenis_jabatan: JenisJabatanLiteral
    jumlah: int
    total_beban_kerja: Decimal
    total_prestasi_kerja: Decimal
    total_kondisi_kerja: Decimal
    total_kelangkaan_profesi: Decimal
    total_tambahan_beban_kerja: Decimal
    total_tambahan_prestasi_kerja: Decimal
    total_tambahan_kondisi_kerja: Decimal
    total_tambahan_kelangkaan_profesi: Decimal
    grand_total: Decimal


class MasterUnitResponse(BaseModel):
    """Satu unit kerja pada master hierarki induk → unit."""

    model_config = ConfigDict(from_attributes=True)

    unit_id: str
    induk_id: str | None = None
    nama_unit: str


class MasterUnitListResponse(BaseModel):
    """Daftar unit kerja (untuk dropdown form besaran struktural)."""

    items: list[MasterUnitResponse]
    total: int
