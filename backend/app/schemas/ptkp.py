"""Skema PTKP Tahunan & Hard-Lock Coretax."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

StatusKawinLiteral = Literal["TK", "K"]
TerCategoryLiteral = Literal["A", "B", "C"]


class PtkpAnnualBase(BaseModel):
    """Payload dasar PTKP tahunan."""

    nip: str = Field(min_length=1, max_length=30)
    nama: str = Field(min_length=1, max_length=150)
    status_kawin: StatusKawinLiteral
    jumlah_tanggungan: int = Field(ge=0, le=3)

    @field_validator("nip")
    @classmethod
    def _normalize_nip(cls, value: str) -> str:
        normalized = value.strip()

        if not normalized:
            raise ValueError("NIP tidak boleh kosong.")

        return normalized


class PtkpAnnualCreate(PtkpAnnualBase):
    """Permintaan tambah satu baris PTKP (sebelum lock)."""


class PtkpAddNewRequest(PtkpAnnualBase):
    """Insert-Only ASN baru (diizinkan pasca-lock)."""

    is_midyear_addition: bool = True


class PtkpAnnualUpdate(BaseModel):
    """Perubahan sebagian data PTKP (ditolak pasca-lock)."""

    nama: str | None = Field(default=None, min_length=1, max_length=150)
    status_kawin: StatusKawinLiteral | None = None
    jumlah_tanggungan: int | None = Field(default=None, ge=0, le=3)


class PtkpAnnualResponse(PtkpAnnualBase):
    """Representasi satu baris PTKP tahunan."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    tahun: int
    ter_category: TerCategoryLiteral
    is_midyear_addition: bool
    created_at: datetime


class PtkpLockRequest(BaseModel):
    """Permintaan kunci PTKP (wajib menyatakan kesiapan Coretax)."""

    statement_accepted: bool = Field(
        description="WAJIB `true`: data PTKP sudah diverifikasi sesuai Coretax.",
    )

    @field_validator("statement_accepted")
    @classmethod
    def _must_accept_statement(cls, value: bool) -> bool:
        if not value:
            raise ValueError(
                "Pernyataan kesiapan Coretax wajib dicentang sebelum mengunci PTKP.",
            )

        return True


class PtkpLockResponse(BaseModel):
    """Status Hard-Lock PTKP."""

    tahun: int
    is_locked: bool
    statement_accepted: bool
    locked_by: int | None = None
    locked_at: datetime | None = None


class PtkpImportError(BaseModel):
    """Satu kesalahan baris pada import PTKP."""

    row: int
    column: str
    message: str


class PtkpImportResponse(BaseModel):
    """Ringkasan hasil import PTKP."""

    tahun: int
    total_rows: int
    created: int
    updated: int
    skipped: int
    errors: list[PtkpImportError]
