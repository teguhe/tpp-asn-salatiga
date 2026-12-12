"""Skema sinkronisasi API Penerima TPP eksternal."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


class RecipientSyncRequest(BaseModel):
    """Permintaan tarik data penerima TPP dari API eksternal."""

    periode: str = Field(pattern=PERIODE_PATTERN, description="Periode `YYYY-MM`.")
    unit_id: str | None = Field(
        default=None,
        max_length=50,
        description="Kosongkan untuk menarik seluruh unit.",
    )


class RecipientSyncResponse(BaseModel):
    """Ringkasan hasil sinkronisasi."""

    periode: str
    unit_id: str | None = None
    fetched: int
    created: int
    updated: int
    mode: str = Field(description="`mock` atau `live`.")


class RecipientResponse(BaseModel):
    """Representasi satu penerima TPP."""

    model_config = ConfigDict(from_attributes=True)

    nip: str
    nama: str
    unit_id: str
    jenis_asn: str
    golongan: str | None = None
    nama_jabatan: str | None = None
    jenis_jabatan: str | None = None
    kelas_jabatan: int
    tmt_spmt: date | None = None
    npwp: str | None = None
    nomor_rekening: str | None = None
