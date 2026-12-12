"""Master Besaran TPP bulanan per OPD/unit/jabatan.

Revision ID: 0004_besaran
Revises: 0003_pengajuan
Create Date: 2026-12-12

Tabel `master_tpp_besaran` menyimpan besaran operasional per periode
(YYYY-MM) untuk 3 jenis jabatan (STRUKTURAL, FUNGSIONAL, PELAKSANA),
masing-masing 4 komponen reguler + 4 komponen tambahan.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_besaran"
down_revision: str | None = "0003_pengajuan"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "master_tpp_besaran",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("kode_opd", sa.String(length=50), nullable=False),
        sa.Column("kode_unit", sa.String(length=50), nullable=False),
        sa.Column("kode_jabatan", sa.String(length=50), nullable=False),
        sa.Column("jenis_jabatan", sa.String(length=20), nullable=False),
        sa.Column("beban_kerja", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("prestasi_kerja", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("kondisi_kerja", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "kelangkaan_profesi",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "tambahan_beban_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "tambahan_prestasi_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "tambahan_kondisi_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "tambahan_kelangkaan_profesi",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_master_tpp_besaran_created_by",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name="fk_master_tpp_besaran_updated_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_master_tpp_besaran"),
        sa.UniqueConstraint(
            "periode",
            "kode_opd",
            "kode_unit",
            "kode_jabatan",
            "jenis_jabatan",
            name="uq_master_tpp_besaran_periode",
        ),
        sa.CheckConstraint(
            "jenis_jabatan IN ('STRUKTURAL','FUNGSIONAL','PELAKSANA')",
            name="ck_master_tpp_besaran_jenis_jabatan",
        ),
    )

    op.create_index(
        "ix_master_tpp_besaran_periode_jenis",
        "master_tpp_besaran",
        ["periode", "jenis_jabatan"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_master_tpp_besaran_periode_jenis",
        table_name="master_tpp_besaran",
    )
    op.drop_table("master_tpp_besaran")
