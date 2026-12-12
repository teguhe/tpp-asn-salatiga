"""Skema pengajuan TPP master-detail (generate, lock, input, hitung)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-4])$"
JenisPengajuanLiteral = Literal["INDUK", "SUSULAN", "REVISI"]
ZERO = Decimal("0")


# ======================================================================
# Generate
# ======================================================================
class GenerateRequest(BaseModel):
    """Permintaan Generate Data pengajuan TPP."""

    periode: str = Field(pattern=PERIODE_PATTERN, description="Periode `YYYY-MM` (01–14).")
    unit_id: str = Field(min_length=1, max_length=50)
    jenis_pengajuan: JenisPengajuanLiteral = "INDUK"
    batch_no: int | None = Field(
        default=None,
        ge=1,
        le=99,
        description="Kosongkan untuk penomoran otomatis.",
    )
    keterangan: str | None = Field(default=None, max_length=500)


class GenerateResponse(BaseModel):
    """Ringkasan hasil Generate Data."""

    id: int
    periode: str
    unit_id: str
    batch_no: int
    jenis_pengajuan: JenisPengajuanLiteral
    jumlah_detail: int
    jumlah_dikecualikan: int
    message: str


# ======================================================================
# Master & Detail
# ======================================================================
class PengajuanMasterResponse(BaseModel):
    """Ringkasan satu pengajuan master (beserta agregat nominal)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    periode: str
    unit_id: str
    batch_no: int
    jenis_pengajuan: JenisPengajuanLiteral
    tanggal_pengajuan: date | None = None
    keterangan: str | None = None
    status_lock: bool
    created_at: datetime
    jumlah_detail: int = 0
    total_bruto: Decimal = ZERO
    total_pph21: Decimal = ZERO
    total_bpjs: Decimal = ZERO
    total_diterima: Decimal = ZERO


class PengajuanDetailResponse(BaseModel):
    """Satu baris detail pengajuan beserta hasil perhitungan."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nip: str
    nama: str | None = None
    jenis_asn: str | None = None

    tl1: int = 0
    tl2: int = 0
    tl3: int = 0
    tl4: int = 0
    psw1: int = 0
    psw2: int = 0
    psw3: int = 0
    psw4: int = 0
    tmk: int = 0

    hari_kerja: int = 0
    hari_hadir: int = 0
    persentase_kehadiran: Decimal | None = None
    potongan_kehadiran_dk_pct: Decimal = ZERO

    jasa_pelayanan: Decimal = ZERO
    zakat: Decimal = ZERO

    tpp_bruto_awal: Decimal = ZERO
    prk_persen: Decimal = ZERO
    dk_persen: Decimal = ZERO
    tpp_diperhitungkan: Decimal = ZERO
    pph21_tpp: Decimal = ZERO
    pph21_final_jaspel: Decimal = ZERO
    pph21_kelebihan_bayar: Decimal = ZERO
    bpjs_ppu_1pct: Decimal = ZERO
    bpjs_apbd_4pct: Decimal = ZERO
    tpp_diterima: Decimal = ZERO

    calculated_at: datetime | None = None


class PengajuanDetailPage(BaseModel):
    """Halaman detail pengajuan (paginasi server-side)."""

    master: PengajuanMasterResponse
    items: list[PengajuanDetailResponse]
    page: int
    page_size: int
    total: int


# ======================================================================
# Lock & Input
# ======================================================================
class LockRequest(BaseModel):
    """Permintaan kunci/buka kunci pengajuan."""

    status_lock: bool
    reason: str | None = Field(default=None, max_length=300)


class DetailInputItem(BaseModel):
    """Input OPD per baris (TL1–TMK, kehadiran, jaspel, zakat)."""

    id: int
    tl1: int = Field(default=0, ge=0, le=31)
    tl2: int = Field(default=0, ge=0, le=31)
    tl3: int = Field(default=0, ge=0, le=31)
    tl4: int = Field(default=0, ge=0, le=31)
    psw1: int = Field(default=0, ge=0, le=31)
    psw2: int = Field(default=0, ge=0, le=31)
    psw3: int = Field(default=0, ge=0, le=31)
    psw4: int = Field(default=0, ge=0, le=31)
    tmk: int = Field(default=0, ge=0, le=31)

    hari_kerja: int = Field(default=0, ge=0, le=31)
    hari_hadir: int = Field(default=0, ge=0, le=31)
    persentase_kehadiran: Decimal | None = Field(default=None, ge=0, le=100)
    jasa_pelayanan: Decimal = Field(default=ZERO, ge=0)
    zakat: Decimal = Field(default=ZERO, ge=0)


class DetailBulkUpdateRequest(BaseModel):
    """Simpan massal input detail (inline edit)."""

    items: list[DetailInputItem] = Field(min_length=1, max_length=1000)


class DetailBulkUpdateResponse(BaseModel):
    """Ringkasan simpan input detail."""

    updated: int
    total: int


# ======================================================================
# Proses Hitung
# ======================================================================
class CalculateRequest(BaseModel):
    """Permintaan Proses Data (hitung) pengajuan."""

    force_unclosed_prior_periods: bool = Field(
        default=False,
        description="Super Admin/Admin Utama: lanjut meski periode sebelumnya belum terkunci.",
    )


class CalculateResponse(BaseModel):
    """Ringkasan hasil Proses Data."""

    id: int
    processed: int
    total_bruto: Decimal
    total_pph21: Decimal
    total_bpjs_ppu: Decimal
    total_bpjs_apbd: Decimal
    total_diterima: Decimal
    calculated_at: datetime
    prior_period_warnings: list[str] = Field(default_factory=list)
