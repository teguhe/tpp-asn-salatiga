"""Skema Dashboard Summary & Monitoring."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

ZERO = Decimal("0")


class DashboardContext(BaseModel):
    """Konteks operator & status sistem (header strip)."""

    user_email: str
    user_name: str
    role: str
    unit_id: str | None = None
    periode: str
    max_period: str
    maintenance_mode: bool
    ptkp_tahun: int
    ptkp_locked: bool


class DashboardKpi(BaseModel):
    """4 KPI sistem + sebaran pengguna."""

    total_users: int
    active_users: int
    users_by_role: dict[str, int] = Field(default_factory=dict)
    total_periods: int
    first_period: str | None = None
    last_period: str | None = None


class DashboardStats(BaseModel):
    """Realisasi nominal periode terpilih."""

    total_tpp_bruto: Decimal = ZERO
    total_tpp_diperhitungkan: Decimal = ZERO
    total_tpp_netto: Decimal = ZERO
    total_pph21: Decimal = ZERO
    total_bpjs_ppu: Decimal = ZERO
    total_bpjs_apbd: Decimal = ZERO
    jumlah_pengajuan: int = 0
    jumlah_pengajuan_locked: int = 0
    jumlah_pencairan_approved: int = 0
    jumlah_asn_dicairkan: int = 0


class OpdProgressRow(BaseModel):
    """Progres pengajuan & pencairan per OPD."""

    unit_id: str
    nama_unit: str | None = None
    jumlah_pengajuan: int = 0
    jumlah_locked: int = 0
    jumlah_asn: int = 0
    tpp_bruto: Decimal = ZERO
    tpp_diterima: Decimal = ZERO
    jumlah_cair: int = 0
    persen_cair: Decimal = ZERO


class DashboardSummaryResponse(BaseModel):
    """Payload Dashboard Summary (Executive Context + KPI + progres OPD)."""

    context: DashboardContext
    kpi: DashboardKpi
    stats: DashboardStats
    per_opd: list[OpdProgressRow] = Field(default_factory=list)
    generated_at: datetime


class MonitoringTppRow(BaseModel):
    """Monitoring TPP per OPD."""

    unit_id: str
    nama_unit: str | None = None
    jumlah_asn: int
    tpp_bruto: Decimal
    tpp_diperhitungkan: Decimal
    tpp_diterima: Decimal


class MonitoringPph21Row(BaseModel):
    """Monitoring PPh 21 per OPD."""

    unit_id: str
    nama_unit: str | None = None
    jumlah_asn: int
    pph21_tpp: Decimal
    pph21_final_jaspel: Decimal
    pph21_kelebihan_bayar: Decimal
    total_pph21: Decimal


class MonitoringBpjsRow(BaseModel):
    """Monitoring BPJS Kesehatan per OPD."""

    unit_id: str
    nama_unit: str | None = None
    jumlah_asn: int
    bpjs_ppu_1pct: Decimal
    bpjs_apbd_4pct: Decimal
    total_bpjs: Decimal
