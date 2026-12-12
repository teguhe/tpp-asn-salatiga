"""Model pengaturan sistem, parameter perhitungan, OPD, dan tarif TPP."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONBType

KATEGORI_OPD: tuple[str, ...] = ("SETDA", "INSPEKTORAT", "PD_LAINNYA")
POLA_KEUANGAN: tuple[str, ...] = ("NON_BLUD", "BLUD_PUSKESMAS", "BLUD_RSUD")
JENIS_ASN: tuple[str, ...] = ("PNS", "PPPK")


class SystemSetting(Base):
    """Pengaturan sistem key-value (mis. `max_period`, `maintenance_mode`)."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_text: Mapped[str | None] = mapped_column(Text)
    value_json: Mapped[Any] = mapped_column(JSONBType)
    is_encrypted: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class CalculationParameter(Base):
    """Parameter potongan per periode (`YYYY-01`..`YYYY-12`, `13`, `14`).

    Seluruh nominal & persentase WAJIB `Numeric`/`Decimal` — dilarang
    `float` (lihat `agents.md` §1.2).
    """

    __tablename__ = "calculation_parameters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), unique=True, nullable=False)

    # Komponen Disiplin Kerja (persentase, 2 desimal).
    tl1: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0.50"))
    tl2: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("1.25"))
    tl3: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("1.50"))
    tl4: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("2.00"))
    psw1: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0.50"))
    psw2: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("1.25"))
    psw3: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("1.50"))
    psw4: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("2.00"))
    tmk: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("3.00"))

    hukdis_ringan: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("25.00"))
    hukdis_sedang: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("25.00"))
    hukdis_berat: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("50.00"))

    cuti_sakit_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0.00"))
    nrb_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0.00"))
    is_nrb_active: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))

    tanggal_aktif_asn: Mapped[date] = mapped_column(Date, nullable=False)
    bpjs_max_cap: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        server_default=text("12000000.00"),
    )

    attendance_below_50_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    attendance_below_50_tiers: Mapped[Any] = mapped_column(
        JSONBType,
        server_default=text(
            '\'[{"max_pct": 40, "deduction_pct": 10.00},'
            ' {"max_pct": 30, "deduction_pct": 20.00}]\'::jsonb'
        ),
    )

    thr_13_policy_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("100.00"))
    is_pph_dtp: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    is_bpjs_exempt: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))

    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class MasterOpd(Base):
    """Master OPD/unit kerja beserta data PA & Bendahara untuk cetak F4."""

    __tablename__ = "master_opd"
    __table_args__ = (
        CheckConstraint(
            "kategori_opd IN ('SETDA','INSPEKTORAT','PD_LAINNYA')",
            name="ck_master_opd_kategori_opd",
        ),
        CheckConstraint(
            "pola_keuangan IN ('NON_BLUD','BLUD_PUSKESMAS','BLUD_RSUD')",
            name="ck_master_opd_pola_keuangan",
        ),
    )

    unit_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    nama_unit: Mapped[str] = mapped_column(String(200), nullable=False)
    kategori_opd: Mapped[str] = mapped_column(String(30), nullable=False)
    pola_keuangan: Mapped[str | None] = mapped_column(
        String(30),
        server_default=text("'NON_BLUD'"),
    )

    pa_nama: Mapped[str | None] = mapped_column(String(150))
    pa_pangkat: Mapped[str | None] = mapped_column(String(100))
    pa_nip: Mapped[str | None] = mapped_column(String(30))

    bendahara_nama: Mapped[str | None] = mapped_column(String(150))
    bendahara_pangkat: Mapped[str | None] = mapped_column(String(100))
    bendahara_nip: Mapped[str | None] = mapped_column(String(30))


class MasterUnit(Base):
    """Hierarki unit kerja (induk OPD → unit posisi).

    Diisi otomatis dari import Master Besaran (kolom induk/unit/nama unit)
    dan dipakai sebagai sumber dropdown pada form besaran struktural.
    Baris akar (OPD) memiliki `induk_id` sama dengan `unit_id`.
    """

    __tablename__ = "master_unit"
    __table_args__ = (Index("ix_master_unit_induk", "induk_id"),)

    unit_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    induk_id: Mapped[str | None] = mapped_column(String(50))
    nama_unit: Mapped[str] = mapped_column(String(200), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class MasterTppTariff(Base):
    """Tarif Basic & Besaran TPP (SK Wali Kota 800.1.12/491/2025)."""

    __tablename__ = "master_tpp_tariffs"
    __table_args__ = (
        CheckConstraint(
            "jenis_asn IN ('PNS','PPPK')",
            name="ck_master_tpp_tariffs_jenis_asn",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tahun: Mapped[int] = mapped_column(Integer, nullable=False)
    kategori_opd: Mapped[str] = mapped_column(String(30), nullable=False)
    unit_id: Mapped[str | None] = mapped_column(String(50))
    jenis_asn: Mapped[str] = mapped_column(String(20), nullable=False)
    jenis_jabatan: Mapped[str] = mapped_column(String(100), nullable=False)
    nama_jabatan_khusus: Mapped[str | None] = mapped_column(String(200))
    kelas_jabatan: Mapped[int] = mapped_column(Integer, nullable=False)

    basic_tpp: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    beban_kerja: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    prestasi_kerja: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    kondisi_kerja: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    kelangkaan_profesi: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    is_tambahan: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class MasterTerBracket(Base):
    """Bracket tarif efektif rata-rata (TER) bulanan PPh 21 — PP 58/2023.

    Tabel ini TIDAK tercantum pada DDL `prd.md` §7 namun diwajibkan oleh
    `tasks.md` 2.3 sebagai sumber tarif TER Kategori A/B/C.
    """

    __tablename__ = "master_ter_brackets"
    __table_args__ = (
        CheckConstraint(
            "kategori IN ('A','B','C')",
            name="ck_master_ter_brackets_kategori",
        ),
        UniqueConstraint(
            "tahun",
            "kategori",
            "bruto_min",
            name="uq_master_ter_brackets_tahun",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tahun: Mapped[int] = mapped_column(Integer, nullable=False)
    kategori: Mapped[str] = mapped_column(String(1), nullable=False)
    bruto_min: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    bruto_max: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    tarif_persen: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    sumber: Mapped[str | None] = mapped_column(String(120))


class MasterPph17Bracket(Base):
    """Bracket progresif Pasal 17 UU HPP (dasar rekonsiliasi akhir periode)."""

    __tablename__ = "master_pph17_brackets"
    __table_args__ = (
        UniqueConstraint("tahun", "pkp_min", name="uq_master_pph17_brackets_tahun"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tahun: Mapped[int] = mapped_column(Integer, nullable=False)
    pkp_min: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    pkp_max: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    tarif_persen: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    sumber: Mapped[str | None] = mapped_column(String(120))
