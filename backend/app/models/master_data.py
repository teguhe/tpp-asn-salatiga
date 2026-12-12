"""Model master data bulanan (penerima, gaji, kinerja, cuti, hukdis, NRB, flag)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONBType


class MasterTppRecipient(Base):
    """Penerima TPP per periode (hasil Pull API eksternal)."""

    __tablename__ = "master_tpp_recipients"
    __table_args__ = (UniqueConstraint("periode", "nip", name="uq_master_tpp_recipients_periode"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str] = mapped_column(String(150), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(50), nullable=False)
    jenis_asn: Mapped[str] = mapped_column(String(20), nullable=False)
    golongan: Mapped[str | None] = mapped_column(String(20))
    jenis_jabatan: Mapped[str | None] = mapped_column(String(100))
    nama_jabatan: Mapped[str | None] = mapped_column(String(200))
    kelas_jabatan: Mapped[int] = mapped_column(Integer, nullable=False)
    tmt_spmt: Mapped[date | None] = mapped_column(Date)
    npwp: Mapped[str | None] = mapped_column(String(30))
    nomor_rekening: Mapped[str | None] = mapped_column(String(50))
    raw_payload: Mapped[Any] = mapped_column(JSONBType)


class MasterSalary(Base):
    """Gaji ASN per periode (import Excel)."""

    __tablename__ = "master_salaries"
    __table_args__ = (UniqueConstraint("periode", "nip", name="uq_master_salaries_periode"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)

    gaji_pokok: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tj_istri: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tj_anak: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tj_struktural: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tj_fungsional: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tj_pelaksana: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    gaji_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    biaya_jabatan: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    iuran_pensiun: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pph21_gaji: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    bpjs_ppu_gaji: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))


class MasterPerformanceScore(Base):
    """Nilai kinerja ASN (1–5) per periode."""

    __tablename__ = "master_performance_scores"
    __table_args__ = (
        UniqueConstraint("periode", "nip", name="uq_master_performance_scores_periode"),
        CheckConstraint(
            "nilai_kinerja BETWEEN 1 AND 5",
            name="ck_master_performance_scores_nilai_kinerja",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str | None] = mapped_column(String(150))
    nilai_kinerja: Mapped[int | None] = mapped_column(SmallInteger)


class MasterLeave(Base):
    """Data cuti ASN per periode."""

    __tablename__ = "master_leaves"
    __table_args__ = (
        UniqueConstraint("periode", "nip", "jenis_cuti", name="uq_master_leaves_periode"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str | None] = mapped_column(String(150))
    jenis_cuti: Mapped[str] = mapped_column(String(10), nullable=False)


class MasterDisciplinaryAction(Base):
    """Hukuman disiplin ASN (1=Ringan, 2=Sedang, 3=Berat)."""

    __tablename__ = "master_disciplinary_actions"
    __table_args__ = (
        UniqueConstraint("periode", "nip", name="uq_master_disciplinary_actions_periode"),
        CheckConstraint(
            "tingkat_hukuman BETWEEN 1 AND 3",
            name="ck_master_disciplinary_actions_tingkat_hukuman",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str | None] = mapped_column(String(150))
    tingkat_hukuman: Mapped[int | None] = mapped_column(SmallInteger)


class MasterNrb(Base):
    """Nilai Rataan Bulanan (NRB) per periode."""

    __tablename__ = "master_nrb"
    __table_args__ = (UniqueConstraint("periode", "nip", name="uq_master_nrb_periode"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str | None] = mapped_column(String(150))
    nilai_nrb: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)


class MasterPeriodFlag(Base):
    """Daftar flag khusus per periode (Kepala Puskesmas, Korwil, 80%, dst.)."""

    __tablename__ = "master_period_flags"
    __table_args__ = (
        UniqueConstraint("periode", "flag_type", "nip", name="uq_master_period_flags_periode"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    flag_type: Mapped[str] = mapped_column(String(40), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str | None] = mapped_column(String(150))
