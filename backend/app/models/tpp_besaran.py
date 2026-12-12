"""Model Besaran TPP bulanan per induk/unit/jabatan.

Berbeda dari `master_tpp_tariffs` (tarif referensi tahunan SK 491/2025),
tabel ini menyimpan **besaran operasional per bulan** yang diisi admin
dan dipakai Calculation Engine.

Istilah identitas baris mengikuti data sumber (e-SIMPEG/SIPD):
- `induk_id`   → kode OPD/induk unit (mis. 117 = Dinas Kebudayaan).
- `unit_id`    → kode unit kerja/posisi (mis. 120 = Subbagian Umum).
- `jabatan_id` → kode jabatan; untuk jenis STRUKTURAL nilainya **sama**
  dengan `unit_id` karena satu unit dijabat satu pejabat struktural.

Tiga kelompok jenis jabatan: STRUKTURAL, FUNGSIONAL, PELAKSANA.
Setiap baris memuat 4 komponen reguler + 4 komponen tambahan.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

JENIS_JABATAN_BESARAN: tuple[str, ...] = ("STRUKTURAL", "FUNGSIONAL", "PELAKSANA")


class MasterTppBesaran(Base, TimestampMixin):
    """Besaran TPP satu jabatan pada satu periode (per induk & unit)."""

    __tablename__ = "master_tpp_besaran"
    __table_args__ = (
        UniqueConstraint(
            "periode",
            "induk_id",
            "unit_id",
            "jabatan_id",
            "jenis_jabatan",
            name="uq_master_tpp_besaran_periode",
        ),
        CheckConstraint(
            "jenis_jabatan IN ('STRUKTURAL','FUNGSIONAL','PELAKSANA')",
            name="ck_master_tpp_besaran_jenis_jabatan",
        ),
        Index(
            "ix_master_tpp_besaran_periode_jenis",
            "periode",
            "jenis_jabatan",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # --- Identitas baris ---
    periode: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    induk_id: Mapped[str] = mapped_column(String(50), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(50), nullable=False)
    jabatan_id: Mapped[str] = mapped_column(String(50), nullable=False)
    jenis_jabatan: Mapped[str] = mapped_column(String(20), nullable=False)

    # --- Label deskriptif (opsional, memudahkan verifikasi di UI) ---
    nama_unit: Mapped[str | None] = mapped_column(String(200))
    nama_jabatan: Mapped[str | None] = mapped_column(String(200))

    # --- 4 komponen reguler ---
    beban_kerja: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )
    prestasi_kerja: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )
    kondisi_kerja: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )
    kelangkaan_profesi: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )

    # --- 4 komponen tambahan ---
    tambahan_beban_kerja: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )
    tambahan_prestasi_kerja: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )
    tambahan_kondisi_kerja: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )
    tambahan_kelangkaan_profesi: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        nullable=False,
        server_default=text("0"),
    )

    # --- Jejak audit ---
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    # ------------------------------------------------------------------
    # Helper domain
    # ------------------------------------------------------------------
    @property
    def total_reguler(self) -> Decimal:
        """Jumlah 4 komponen reguler."""
        return (
            self.beban_kerja
            + self.prestasi_kerja
            + self.kondisi_kerja
            + self.kelangkaan_profesi
        )

    @property
    def total_tambahan(self) -> Decimal:
        """Jumlah 4 komponen tambahan."""
        return (
            self.tambahan_beban_kerja
            + self.tambahan_prestasi_kerja
            + self.tambahan_kondisi_kerja
            + self.tambahan_kelangkaan_profesi
        )

    @property
    def total_besaran(self) -> Decimal:
        """Total besaran TPP (reguler + tambahan)."""
        return self.total_reguler + self.total_tambahan
