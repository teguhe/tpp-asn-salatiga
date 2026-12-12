"""Model Penetapan Pencairan TPP — sumber resmi Outbound REST API.

Aturan kunci (`agents.md` §1.3): Outbound API hanya boleh membaca baris
`pencairan_approval_items` dengan `is_active_approved = TRUE`.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

STATUS_PENCAIRAN: tuple[str, ...] = ("APPROVED", "REVOKED")


class PencairanApproval(Base):
    """Kepala penetapan pencairan (immutable snapshot, auto-lock)."""

    __tablename__ = "pencairan_approvals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('APPROVED','REVOKED')",
            name="ck_pencairan_approvals_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(50), nullable=False)
    id_pengajuan: Mapped[int] = mapped_column(
        ForeignKey("pengajuan_master.id"),
        nullable=False,
    )
    nomor_penetapan: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)

    total_pegawai: Mapped[int] = mapped_column(Integer, nullable=False)
    total_bruto: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_pph21: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_bpjs_ppu: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_bpjs_apbd: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    total_diterima: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)

    statement_accepted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'APPROVED'"),
    )

    approved_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    revoked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list[PencairanApprovalItem]] = relationship(
        back_populates="approval",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PencairanApprovalItem(Base):
    """Snapshot rincian ASN yang ditetapkan cair (dibaca Outbound API)."""

    __tablename__ = "pencairan_approval_items"
    __table_args__ = (
        # Satu NIP hanya boleh aktif sekali per periode (partial unique index).
        Index(
            "uq_active_pencairan_periode_nip",
            "periode",
            "nip",
            unique=True,
            postgresql_where=text("is_active_approved = TRUE"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    approval_id: Mapped[int] = mapped_column(
        ForeignKey("pencairan_approvals.id", ondelete="CASCADE"),
        nullable=False,
    )
    id_pengajuan_detail: Mapped[int] = mapped_column(
        ForeignKey("pengajuan_detail.id"),
        nullable=False,
    )

    periode: Mapped[str] = mapped_column(String(7), nullable=False)
    unit_id: Mapped[str] = mapped_column(String(50), nullable=False)
    nip: Mapped[str] = mapped_column(String(30), nullable=False)
    nama: Mapped[str] = mapped_column(String(150), nullable=False)
    jenis_asn: Mapped[str] = mapped_column(String(20), nullable=False)
    nomor_rekening: Mapped[str | None] = mapped_column(String(50))
    npwp: Mapped[str | None] = mapped_column(String(30))

    tpp_bruto: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    tpp_beban_kerja: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_prestasi_kerja: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_kondisi_kerja: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_kelangkaan_profesi: Mapped[Decimal] = mapped_column(
        Numeric(15, 2),
        server_default=text("0"),
    )
    jasa_pelayanan: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pph21_tpp: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    pph21_final_jaspel: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    bpjs_ppu_1pct: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    bpjs_apbd_4pct: Mapped[Decimal] = mapped_column(Numeric(15, 2), server_default=text("0"))
    tpp_diterima: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)

    is_active_approved: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )

    approval: Mapped[PencairanApproval] = relationship(back_populates="items")
