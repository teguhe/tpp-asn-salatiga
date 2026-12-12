"""Skema Setting: Periode Maksimal, Maintenance, Telegram, Parameter."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PERIODE_PATTERN = r"^\d{4}-(0[1-9]|1[0-4])$"


class MaxPeriodResponse(BaseModel):
    """Periode maksimal yang berlaku."""

    max_period: str = Field(description="Format `YYYY-MM` (bulan 01–12) atau `YYYY-13`/`YYYY-14`.")


class MaxPeriodUpdateRequest(BaseModel):
    """Permintaan ubah Periode Maksimal (Super Admin)."""

    max_period: str = Field(pattern=PERIODE_PATTERN, description="Format `YYYY-MM`.")

    @field_validator("max_period")
    @classmethod
    def _validate_month(cls, value: str) -> str:
        month = int(value.split("-")[1])

        if month not in {*range(1, 13), 13, 14}:
            raise ValueError("Bulan periode harus 01–12, 13 (THR), atau 14 (TPP 13).")

        return value


class MaintenanceStatusResponse(BaseModel):
    """Status maintenance mode."""

    maintenance_mode: bool
    updated_at: datetime | None = None


class MaintenanceUpdateRequest(BaseModel):
    """Permintaan toggle maintenance mode."""

    maintenance_mode: bool


class TelegramConfigResponse(BaseModel):
    """Konfigurasi Telegram (token selalu dimasking)."""

    enabled: bool
    chat_id: str | None = None
    bot_token_masked: str | None = None
    has_token: bool = False
    updated_at: datetime | None = None


class TelegramConfigUpdateRequest(BaseModel):
    """Permintaan ubah konfigurasi Telegram (Super Admin)."""

    enabled: bool = False
    chat_id: str | None = Field(default=None, max_length=64)
    bot_token: str | None = Field(
        default=None,
        max_length=255,
        description="Kosongkan bila tidak ingin mengganti token tersimpan.",
    )


class TelegramTestRequest(BaseModel):
    """Permintaan kirim pesan uji Telegram."""

    message: str = Field(
        default="Uji coba notifikasi e-TPP ASN Pemerintah Kota Salatiga.",
        max_length=500,
    )


class CalculationParameterResponse(BaseModel):
    """Parameter perhitungan per periode."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    periode: str
    tl1: Decimal
    tl2: Decimal
    tl3: Decimal
    tl4: Decimal
    psw1: Decimal
    psw2: Decimal
    psw3: Decimal
    psw4: Decimal
    tmk: Decimal
    hukdis_ringan: Decimal
    hukdis_sedang: Decimal
    hukdis_berat: Decimal
    cuti_sakit_pct: Decimal
    nrb_pct: Decimal
    is_nrb_active: bool
    tanggal_aktif_asn: date
    bpjs_max_cap: Decimal
    attendance_below_50_enabled: bool
    attendance_below_50_tiers: list[dict] | None = None
    thr_13_policy_pct: Decimal
    is_pph_dtp: bool
    is_bpjs_exempt: bool
    updated_at: datetime | None = None


class CalculationParameterUpdateRequest(BaseModel):
    """Perubahan parameter perhitungan (semua opsional)."""

    tl1: Decimal | None = Field(default=None, ge=0, le=100)
    tl2: Decimal | None = Field(default=None, ge=0, le=100)
    tl3: Decimal | None = Field(default=None, ge=0, le=100)
    tl4: Decimal | None = Field(default=None, ge=0, le=100)
    psw1: Decimal | None = Field(default=None, ge=0, le=100)
    psw2: Decimal | None = Field(default=None, ge=0, le=100)
    psw3: Decimal | None = Field(default=None, ge=0, le=100)
    psw4: Decimal | None = Field(default=None, ge=0, le=100)
    tmk: Decimal | None = Field(default=None, ge=0, le=100)
    hukdis_ringan: Decimal | None = Field(default=None, ge=0, le=100)
    hukdis_sedang: Decimal | None = Field(default=None, ge=0, le=100)
    hukdis_berat: Decimal | None = Field(default=None, ge=0, le=100)
    cuti_sakit_pct: Decimal | None = Field(default=None, ge=0, le=100)
    nrb_pct: Decimal | None = Field(default=None, ge=0, le=100)
    is_nrb_active: bool | None = None
    tanggal_aktif_asn: date | None = None
    bpjs_max_cap: Decimal | None = Field(default=None, ge=0)
    attendance_below_50_enabled: bool | None = None
    attendance_below_50_tiers: list[dict] | None = None
    thr_13_policy_pct: Decimal | None = Field(default=None, ge=0, le=100)
    is_pph_dtp: bool | None = None
    is_bpjs_exempt: bool | None = None
