"""Model pengajuan TPP master-detail (multi-batch INDUK/SUSULAN/REVISI)."""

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
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONBType

JENIS_PENGAJUAN: tuple[str, ...] = ("INDUK", "SUSULAN", "REVISI")


class PengajuanMaster(Base):
    """Kepala pengajuan TPP per OPD per periode (multi-riwayat via `batch_no`)."""

    __tablename__ = "pengajuan_master"
    __table_args__ = (
        UniqueConstraint("periode", "unit_id", "batch_no", name="uq_pengajuan_batch"),
        CheckConstraint(
            "jenis_pengajuan IN ('INDUK','SUSULAN','REVISI')",
            name="ck_pengajuan_master_jenis_pengajuan",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(50), nullable=False)
    batch_no: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("1"))
    jenis_pengajuan: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'INDUK'"),
    )
    tanggal_pengajuan: Mapped[date | None] = mapped_column(
        Date,
        server_default=func.current_date(),
    )
    keterangan: Mapped[str | None] = mapped_column(Text)
    status_lock: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    details: Mapped[list[PengajuanDetail]] = relationship(
        back_populates="pengajuan",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PengajuanDetail(Base):
    """Baris detail pengajuan TPP per NIP beserta snapshot perhitungan."""

    __tablename__ = "pengajuan_detail"
    __table_args__ = (
        UniqueConstraint("id_pengajuan", "nip", name="uq_pengajuan_detail_id_pengajuan"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_pengajuan: Mapped[int] = mapped_column(
        ForeignKey("pengajuan_master.id", ondelete="CASCADE"),
        nullable=False,
    )
    nip: Mapped[str] = mapped_column(String(30), nullable=False)

    # Input komponen Disiplin Kerja.
    tl1: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    tl2: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    tl3: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    tl4: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    psw1: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    psw2: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    psw3: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    psw4: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    tmk: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))

    hari_kerja: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    hari_hadir: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    persentase_kehadiran: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    potongan_kehadiran_dk_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        server_default=text("0.00"),
    )

    jasa_pelayanan: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    zakat: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))

    # Hasil perhitungan (diisi Calculation Engine Phase 4).
    tpp_bruto_awal: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    prk_persen: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("70.00"))
    dk_persen: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("30.00"))
    tpp_diperhitungkan: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pph21_tpp: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pph21_final_jaspel: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pph21_kelebihan_bayar: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        server_default=text("0"),
    )
    bpjs_ppu_1pct: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    bpjs_apbd_4pct: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_diterima: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))

    calc_snapshot: Mapped[Any] = mapped_column(JSONBType)
    calculated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    pengajuan: Mapped[PengajuanMaster] = relationship(back_populates="details")
