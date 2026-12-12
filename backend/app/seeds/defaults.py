"""Nilai default setting sistem & parameter perhitungan (SE TPP 2026).

Sumber default: `prd.md` §5.4 (SE Wali Kota 800.1.10.3/1274) dan
`tasks.md` 2.3. Seluruh nilai moneter/persentase memakai `Decimal`.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.models.system import CalculationParameter, MasterOpd, SystemSetting

DEFAULT_YEAR = 2026
DEFAULT_MAX_PERIOD = "2027-12"

# Default potongan Disiplin Kerja (persen).
DEFAULT_DK_PARAMETERS: dict[str, Decimal] = {
    "tl1": Decimal("0.50"),
    "tl2": Decimal("1.25"),
    "tl3": Decimal("1.50"),
    "tl4": Decimal("2.00"),
    "psw1": Decimal("0.50"),
    "psw2": Decimal("1.25"),
    "psw3": Decimal("1.50"),
    "psw4": Decimal("2.00"),
    "tmk": Decimal("3.00"),
    "hukdis_ringan": Decimal("25.00"),
    "hukdis_sedang": Decimal("25.00"),
    "hukdis_berat": Decimal("50.00"),
    "cuti_sakit_pct": Decimal("0.00"),
    "nrb_pct": Decimal("0.00"),
    "bpjs_max_cap": Decimal("12000000.00"),
    "thr_13_policy_pct": Decimal("100.00"),
}

# Tier potongan kehadiran < 50% (hanya memotong komponen DK).
DEFAULT_ATTENDANCE_TIERS: list[dict[str, float]] = [
    {"max_pct": 40, "deduction_pct": 10.00},
    {"max_pct": 30, "deduction_pct": 20.00},
]


def build_calculation_parameters(tahun: int = DEFAULT_YEAR) -> list[CalculationParameter]:
    """Bangun parameter default untuk 12 periode + THR (13) + TPP 13 (14)."""
    periods = [f"{tahun}-{month:02d}" for month in range(1, 13)]
    periods.extend([f"{tahun}-13", f"{tahun}-14"])

    return [
        CalculationParameter(
            periode=periode,
            tanggal_aktif_asn=date(tahun, 1, 1),
            is_nrb_active=False,
            is_pph_dtp=periode.endswith(("-13", "-14")),
            is_bpjs_exempt=periode.endswith(("-13", "-14")),
            attendance_below_50_enabled=True,
            attendance_below_50_tiers=DEFAULT_ATTENDANCE_TIERS,
            **DEFAULT_DK_PARAMETERS,
        )
        for periode in periods
    ]


def build_system_settings(max_period: str = DEFAULT_MAX_PERIOD) -> list[SystemSetting]:
    """Setting sistem awal (Periode Maksimal, maintenance, dsb.)."""
    return [
        SystemSetting(
            key="max_period",
            value_text=max_period,
            value_json={"max_period": max_period},
        ),
        SystemSetting(
            key="maintenance_mode",
            value_text="false",
            value_json={"enabled": False},
        ),
        SystemSetting(
            key="app_identity",
            value_text="e-TPP ASN Pemerintah Kota Salatiga",
            value_json={
                "name": "e-TPP ASN Pemerintah Kota Salatiga",
                "version": "1.0.0",
                "developer": "Teguh Prasetyo",
                "email": "teguhe@gmail.com",
                "telegram": "@teguhe",
            },
        ),
        SystemSetting(
            key="telegram_enabled",
            value_text="false",
            value_json={"enabled": False},
        ),
        SystemSetting(
            key="backup_encryption",
            value_text="AES-256-GCM",
            value_json={"algo": "AES-256-GCM", "retention_days": 30},
        ),
        SystemSetting(
            key="ptkp_lock_required",
            value_text="true",
            value_json={"required": True},
        ),
        SystemSetting(
            key="pencairan_auto_lock",
            value_text="true",
            value_json={"auto_lock_after_approve": True},
        ),
        SystemSetting(
            key="external_tpp_api",
            value_text=None,
            value_json={"mock_mode": True, "url": None},
        ),
    ]


def build_sample_opd() -> list[MasterOpd]:
    """Contoh master OPD untuk pengembangan lokal (bukan data resmi)."""
    samples = [
        ("SETDA", "Sekretariat Daerah", "SETDA", "NON_BLUD"),
        ("INSPEKTORAT", "Inspektorat Daerah", "INSPEKTORAT", "NON_BLUD"),
        ("DISKOMINFO", "Dinas Komunikasi dan Informatika", "PD_LAINNYA", "NON_BLUD"),
        ("DINKES", "Dinas Kesehatan", "PD_LAINNYA", "BLUD_PUSKESMAS"),
        ("DISDIK", "Dinas Pendidikan", "PD_LAINNYA", "NON_BLUD"),
    ]

    return [
        MasterOpd(
            unit_id=unit_id,
            nama_unit=nama_unit,
            kategori_opd=kategori,
            pola_keuangan=pola,
        )
        for unit_id, nama_unit, kategori, pola in samples
    ]
