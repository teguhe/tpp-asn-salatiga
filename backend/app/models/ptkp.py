"""Model PTKP tahunan, kunci Coretax, dan Master Khusus PPh 21 Final."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

KATEGORI_KHUSUS: tuple[str, ...] = ("PLT_PLH_PJ", "TUBEL_BEASISWA", "PENUGASAN")


class PtkpAnnualLock(Base):
    """Kunci PTKP tahunan (Hard-Lock Coretax). Satu baris per tahun."""

    __tablename__ = "ptkp_annual_locks"

    tahun: Mapped[int] = mapped_column(Integer, primary_key=True)
    is_locked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    statement_accepted: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    locked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MasterPtkpAnnual(Base):
    """Data PTKP tahunan per NIP (status kawin, tanggungan, kategori TER)."""

    __tablename__ = "master_ptkp_annual"
    __table_args__ = (
        UniqueConstraint("tahun", "nip", name="uq_master_ptkp_annual_tahun"),
        CheckConstraint("status_kawin IN ('TK','K')", name="ck_master_ptkp_annual_status_kawin"),
        CheckConstraint(
            "jumlah_tanggungan BETWEEN 0 AND 3",
            name="ck_master_ptkp_annual_jumlah_tanggungan",
        ),
        CheckConstraint("ter_category IN ('A','B','C')", name="ck_master_ptkp_annual_ter_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tahun: Mapped[int] = mapped_column(Integer, nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str] = mapped_column(String(150), nullable=False)
    status_kawin: Mapped[str] = mapped_column(String(5), nullable=False)
    jumlah_tanggungan: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    ter_category: Mapped[str] = mapped_column(String(1), nullable=False)
    is_midyear_addition: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class MasterSpecialFinalTpp(Base):
    """Master Khusus PPh 21 Final (Plt/Plh/Pj, Tubel, Penugasan)."""

    __tablename__ = "master_special_final_tpp"
    __table_args__ = (
        CheckConstraint(
            "kategori IN ('PLT_PLH_PJ','TUBEL_BEASISWA','PENUGASAN')",
            name="ck_master_special_final_tpp_kategori",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(50), nullable=False)
    kategori: Mapped[str] = mapped_column(String(30), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str] = mapped_column(String(150), nullable=False)

    jabatan_definitif: Mapped[str | None] = mapped_column(String(200))
    jabatan_dirangkap: Mapped[str | None] = mapped_column(String(200))
    tgl_mulai: Mapped[date | None] = mapped_column(Date)
    tgl_selesai: Mapped[date | None] = mapped_column(Date)

    tpp_bk: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_pk: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_kk: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_kp: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pot_nrb: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))

    tarif_pph_final: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0"))
    pph21_final: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_diterima: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))

    nomor_rekening: Mapped[str | None] = mapped_column(String(50))
    npwp: Mapped[str | None] = mapped_column(String(30))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    @property
    def tpp_kriteria(self) -> Decimal:
        """Jumlah 4 kriteria TPP (reguler)."""
        return self.tpp_bk + self.tpp_pk + self.tpp_kk + self.tpp_kp
