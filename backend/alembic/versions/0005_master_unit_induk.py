"""Master Besaran TPP bulanan per induk/unit/jabatan.

Revision ID: 0005_besaran_induk
Revises: 0004_besaran
Create Date: 2026-12-13

Perubahan mengikuti data sumber (e-SIMPEG/SIPD):
1. `kode_opd` → `induk_id`, `kode_unit` → `unit_id`,
   `kode_jabatan` → `jabatan_id` (untuk STRUKTURAL `jabatan_id = unit_id`).
2. Tambah label deskriptif `nama_unit` & `nama_jabatan`.
3. Tabel `master_unit` (hierarki induk → unit) untuk dropdown form
   struktural dan auto-isi nama unit/jabatan.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_besaran_induk"
down_revision: str | None = "0004_besaran"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "master_tpp_besaran",
        "kode_opd",
        new_column_name="induk_id",
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
    op.alter_column(
        "master_tpp_besaran",
        "kode_unit",
        new_column_name="unit_id",
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
    op.alter_column(
        "master_tpp_besaran",
        "kode_jabatan",
        new_column_name="jabatan_id",
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )

    op.add_column(
        "master_tpp_besaran",
        sa.Column("nama_unit", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "master_tpp_besaran",
        sa.Column("nama_jabatan", sa.String(length=200), nullable=True),
    )

    op.drop_constraint(
        "uq_master_tpp_besaran_periode",
        "master_tpp_besaran",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_master_tpp_besaran_periode",
        "master_tpp_besaran",
        ["periode", "induk_id", "unit_id", "jabatan_id", "jenis_jabatan"],
    )

    op.create_table(
        "master_unit",
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("induk_id", sa.String(length=50), nullable=True),
        sa.Column("nama_unit", sa.String(length=200), nullable=False),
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
        sa.PrimaryKeyConstraint("unit_id", name="pk_master_unit"),
    )
    op.create_index("ix_master_unit_induk", "master_unit", ["induk_id"])


def downgrade() -> None:
    op.drop_index("ix_master_unit_induk", table_name="master_unit")
    op.drop_table("master_unit")

    op.drop_constraint(
        "uq_master_tpp_besaran_periode",
        "master_tpp_besaran",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_master_tpp_besaran_periode",
        "master_tpp_besaran",
        ["periode", "kode_opd", "kode_unit", "kode_jabatan", "jenis_jabatan"],
    )

    op.drop_column("master_tpp_besaran", "nama_jabatan")
    op.drop_column("master_tpp_besaran", "nama_unit")

    op.alter_column(
        "master_tpp_besaran",
        "jabatan_id",
        new_column_name="kode_jabatan",
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
    op.alter_column(
        "master_tpp_besaran",
        "unit_id",
        new_column_name="kode_unit",
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
    op.alter_column(
        "master_tpp_besaran",
        "induk_id",
        new_column_name="kode_opd",
        existing_type=sa.String(length=50),
        existing_nullable=False,
    )
