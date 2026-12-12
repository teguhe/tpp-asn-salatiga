"""Skema Penetapan Pencairan TPP & Outbound REST API."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-4])$"
ZERO = Decimal("0")
StatusPencairanLiteral = Literal["APPROVED", "REVOKED"]


# ======================================================================
# Tahap 1 — Pilih Riwayat Pengajuan
# ======================================================================
class PencairanHistoryOption(BaseModel):
    """Opsi riwayat pengajuan yang sudah dihitung untuk dropdown Admin OPD."""

    id_pengajuan: int
    periode: str
    unit_id: str
    batch_no: int
    jenis_pengajuan: Literal["INDUK", "SUSULAN", "REVISI"]
    jumlah_pegawai: int
    sudah_ditetapkan: int
    belum_ditetapkan: int
    total_bruto: Decimal
    calculated_at: datetime | None = None
    label: str


# ======================================================================
# Tahap 2 — Approve
# ======================================================================
class ApproveRequest(BaseModel):
    """Penetapan pencairan (Select All / Partial)."""

    id_pengajuan: int = Field(gt=0)
    detail_ids: list[int] = Field(min_length=1, max_length=5000)
    statement_accepted: bool = Field(
        description="WAJIB `true`: Admin OPD menyatakan kebenaran data.",
    )
    nomor_penetapan: str | None = Field(
        default=None,
        max_length=80,
        description="Kosongkan untuk penomoran otomatis.",
    )

    @field_validator("detail_ids")
    @classmethod
    def _unique_detail_ids(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("detail_ids mengandung duplikat.")

        return value

    @field_validator("statement_accepted")
    @classmethod
    def _must_accept(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Pernyataan Admin OPD wajib dicentang.")

        return True


class PencairanItemResponse(BaseModel):
    """Snapshot immutable satu ASN yang ditetapkan cair."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    id_pengajuan_detail: int
    periode: str
    unit_id: str
    nip: str
    nama: str
    jenis_asn: str
    nomor_rekening: str | None = None
    npwp: str | None = None

    tpp_bruto: Decimal
    tpp_beban_kerja: Decimal = ZERO
    tpp_prestasi_kerja: Decimal = ZERO
    tpp_kondisi_kerja: Decimal = ZERO
    tpp_kelangkaan_profesi: Decimal = ZERO
    jasa_pelayanan: Decimal = ZERO

    pph21_tpp: Decimal = ZERO
    pph21_final_jaspel: Decimal = ZERO
    bpjs_ppu_1pct: Decimal = ZERO
    bpjs_apbd_4pct: Decimal = ZERO
    tpp_diterima: Decimal = ZERO

    is_active_approved: bool = True


class PencairanApprovalResponse(BaseModel):
    """Ringkasan satu penetapan pencairan."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    periode: str
    unit_id: str
    id_pengajuan: int
    nomor_penetapan: str
    total_pegawai: int
    total_bruto: Decimal
    total_pph21: Decimal
    total_bpjs_ppu: Decimal
    total_bpjs_apbd: Decimal
    total_diterima: Decimal
    statement_accepted: bool
    status: StatusPencairanLiteral
    approved_by: int
    approved_at: datetime
    revoked_by: int | None = None
    revoked_at: datetime | None = None
    revoke_reason: str | None = None


class PencairanApprovalDetailResponse(PencairanApprovalResponse):
    """Penetapan pencairan beserta seluruh snapshot item."""

    items: list[PencairanItemResponse] = Field(default_factory=list)


class ApproveResponse(BaseModel):
    """Respons berhasil menetapkan pencairan."""

    approval: PencairanApprovalDetailResponse
    message: str


class RevokeRequest(BaseModel):
    """Permintaan pembatalan penetapan pencairan."""

    reason: str = Field(
        min_length=5,
        max_length=500,
        description="Alasan pembatalan (wajib, tercatat di audit trail).",
    )


# ======================================================================
# Outbound REST API
# ======================================================================
class ExternalPencairanSummaryRow(BaseModel):
    """Rekap pencairan APPROVED per OPD & jenis ASN."""

    unit_id: str
    jenis_asn: str
    jumlah: int
    total_bruto: Decimal
    total_pph21: Decimal
    total_bpjs_ppu: Decimal
    total_bpjs_apbd: Decimal
    total_diterima: Decimal


class ExternalPencairanSummaryResponse(BaseModel):
    """Payload `/external/pencairan/summary`."""

    periode: str
    generated_at: datetime
    total_records: int
    total_bruto: Decimal
    total_pph21: Decimal
    total_bpjs_ppu: Decimal
    total_bpjs_apbd: Decimal
    total_diterima: Decimal
    data: list[ExternalPencairanSummaryRow]


class ExternalPencairanItem(BaseModel):
    """Payload `/external/pencairan/items` (snapshot immutable)."""

    nomor_penetapan: str
    unit_id: str
    nip: str
    nama: str
    jenis_asn: str
    nomor_rekening: str | None = None
    npwp: str | None = None
    tpp_bruto: Decimal
    rincian_kriteria: dict[str, Decimal]
    jasa_pelayanan: Decimal = ZERO
    pph21_tpp: Decimal = ZERO
    pph21_final_jaspel: Decimal = ZERO
    bpjs_ppu_1pct: Decimal = ZERO
    bpjs_apbd_4pct: Decimal = ZERO
    tpp_diterima: Decimal
    approved_by_email: str | None = None
    approved_at: datetime


class ExternalPencairanItemsResponse(BaseModel):
    """Payload `/external/pencairan/items`."""

    periode: str
    generated_at: datetime
    total_records: int
    data: list[ExternalPencairanItem]
