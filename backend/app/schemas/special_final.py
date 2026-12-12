"""Skema Master Khusus PPh 21 Final (Plt/Plh/Pj, Tubel, Penugasan)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-4])$"
ZERO = Decimal("0")
KategoriFinalLiteral = Literal["PLT_PLH_PJ", "TUBEL_BEASISWA", "PENUGASAN"]


class SpecialFinalBase(BaseModel):
    """Payload dasar satu baris Master Khusus PPh 21 Final."""

    periode: str = Field(pattern=PERIODE_PATTERN)
    unit_id: str = Field(min_length=1, max_length=50)
    kategori: KategoriFinalLiteral
    nip: str = Field(min_length=1, max_length=30)
    nama: str = Field(min_length=1, max_length=150)

    jabatan_definitif: str | None = Field(default=None, max_length=200)
    jabatan_dirangkap: str | None = Field(default=None, max_length=200)
    tgl_mulai: date | None = None
    tgl_selesai: date | None = None

    tpp_bk: Decimal = Field(default=ZERO, ge=0)
    tpp_pk: Decimal = Field(default=ZERO, ge=0)
    tpp_kk: Decimal = Field(default=ZERO, ge=0)
    tpp_kp: Decimal = Field(default=ZERO, ge=0)
    pot_nrb: Decimal = Field(default=ZERO, ge=0)
    tarif_pph_final: Decimal = Field(default=ZERO, ge=0, le=100)

    nomor_rekening: str | None = Field(default=None, max_length=50)
    npwp: str | None = Field(default=None, max_length=30)

    @field_validator("unit_id", "nip")
    @classmethod
    def _normalize_code(cls, value: str) -> str:
        normalized = value.strip().upper()

        if not normalized:
            raise ValueError("Nilai tidak boleh kosong.")

        return normalized

    @field_validator("nip")
    @classmethod
    def _keep_nip(cls, value: str) -> str:
        return value.strip()


class SpecialFinalCreate(SpecialFinalBase):
    """Permintaan tambah baris PPh Final."""


class SpecialFinalUpdate(BaseModel):
    """Perubahan sebagian (semua opsional)."""

    jabatan_definitif: str | None = Field(default=None, max_length=200)
    jabatan_dirangkap: str | None = Field(default=None, max_length=200)
    tgl_mulai: date | None = None
    tgl_selesai: date | None = None
    tpp_bk: Decimal | None = Field(default=None, ge=0)
    tpp_pk: Decimal | None = Field(default=None, ge=0)
    tpp_kk: Decimal | None = Field(default=None, ge=0)
    tpp_kp: Decimal | None = Field(default=None, ge=0)
    pot_nrb: Decimal | None = Field(default=None, ge=0)
    tarif_pph_final: Decimal | None = Field(default=None, ge=0, le=100)
    nomor_rekening: str | None = Field(default=None, max_length=50)
    npwp: str | None = Field(default=None, max_length=30)


class SpecialFinalResponse(SpecialFinalBase):
    """Representasi baris PPh Final beserta hasil hitung."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    tpp_kriteria: Decimal
    pph21_final: Decimal
    tpp_diterima: Decimal
    created_at: datetime


class SpecialFinalCalculateRequest(BaseModel):
    """Permintaan hitung otomatis PPh Final satu periode/OPD."""

    periode: str = Field(pattern=PERIODE_PATTERN)
    unit_id: str = Field(min_length=1, max_length=50)


class SpecialFinalCalculateResponse(BaseModel):
    """Ringkasan hasil hitung otomatis."""

    processed: int
    total_kriteria: Decimal
    total_pph21_final: Decimal
    total_diterima: Decimal


class SpecialFinalImportResponse(BaseModel):
    """Ringkasan import massal PPh Final."""

    total_rows: int
    created: int
    updated: int
    skipped: int
    errors: list[dict[str, object]] = Field(default_factory=list)
