"""Registrasi seluruh model SQLAlchemy e-TPP ASN.

Modul ini WAJIB diimpor oleh `alembic/env.py` agar `Base.metadata`
mencakup semua tabel saat autogenerate/upgrade.
"""

from __future__ import annotations

from app.models.api_key import ApiAccessLog, ApiKey
from app.models.audit import ActivityLog, BackupLog
from app.models.base import Base, JSONBType, TimestampMixin
from app.models.master_data import (
    MasterDisciplinaryAction,
    MasterLeave,
    MasterNrb,
    MasterPerformanceScore,
    MasterPeriodFlag,
    MasterSalary,
    MasterTppRecipient,
)
from app.models.pencairan import PencairanApproval, PencairanApprovalItem
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.ptkp import MasterPtkpAnnual, MasterSpecialFinalTpp, PtkpAnnualLock
from app.models.system import (
    CalculationParameter,
    MasterOpd,
    MasterPph17Bracket,
    MasterTerBracket,
    MasterTppTariff,
    MasterUnit,
    SystemSetting,
)
from app.models.tpp_besaran import JENIS_JABATAN_BESARAN, MasterTppBesaran
from app.models.user import USER_ROLES, User

__all__ = [
    "ActivityLog",
    "ApiAccessLog",
    "ApiKey",
    "BackupLog",
    "Base",
    "CalculationParameter",
    "JSONBType",
    "JENIS_JABATAN_BESARAN",
    "MasterDisciplinaryAction",
    "MasterLeave",
    "MasterNrb",
    "MasterOpd",
    "MasterPerformanceScore",
    "MasterPeriodFlag",
    "MasterPph17Bracket",
    "MasterPtkpAnnual",
    "MasterSalary",
    "MasterSpecialFinalTpp",
    "MasterTerBracket",
    "MasterTppBesaran",
    "MasterTppRecipient",
    "MasterTppTariff",
    "MasterUnit",
    "PencairanApproval",
    "PencairanApprovalItem",
    "PengajuanDetail",
    "PengajuanMaster",
    "PtkpAnnualLock",
    "SystemSetting",
    "TimestampMixin",
    "USER_ROLES",
    "User",
]
