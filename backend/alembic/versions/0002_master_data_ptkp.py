"""Master data bulanan, PTKP tahunan (Hard-Lock), dan Master Khusus PPh Final.

Revision ID: 0002_master
Revises: 0001_core
Create Date: 2026-12-12

Mencakup tabel: master_tpp_recipients, master_salaries,
master_performance_scores, master_leaves, master_disciplinary_actions,
master_nrb, master_period_flags, ptkp_annual_locks, master_ptkp_annual,
master_special_final_tpp.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_master"
down_revision: str | None = "0001_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Penerima TPP (Pull API eksternal) & Gaji ASN
    # ------------------------------------------------------------------
    op.create_table(
        "master_tpp_recipients",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("jenis_asn", sa.String(length=20), nullable=False),
        sa.Column("golongan", sa.String(length=20), nullable=True),
        sa.Column("jenis_jabatan", sa.String(length=100), nullable=True),
        sa.Column("nama_jabatan", sa.String(length=200), nullable=True),
        sa.Column("kelas_jabatan", sa.Integer(), nullable=False),
        sa.Column("tmt_spmt", sa.Date(), nullable=True),
        sa.Column("npwp", sa.String(length=30), nullable=True),
        sa.Column("nomor_rekening", sa.String(length=50), nullable=True),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_tpp_recipients"),
        sa.UniqueConstraint("periode", "nip", name="uq_master_tpp_recipients_periode"),
    )

    op.create_table(
        "master_salaries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("gaji_pokok", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("tj_istri", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("tj_anak", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "tj_struktural",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "tj_fungsional",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "tj_pelaksana",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("gaji_bruto", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "biaya_jabatan",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "iuran_pensiun",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("pph21_gaji", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "bpjs_ppu_gaji",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_master_salaries"),
        sa.UniqueConstraint("periode", "nip", name="uq_master_salaries_periode"),
    )

    # ------------------------------------------------------------------
    # 2. Kinerja, Cuti, Hukdis, NRB, Flag Khusus
    # ------------------------------------------------------------------
    op.create_table(
        "master_performance_scores",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=True),
        sa.Column("nilai_kinerja", sa.SmallInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_performance_scores"),
        sa.UniqueConstraint("periode", "nip", name="uq_master_performance_scores_periode"),
        sa.CheckConstraint(
            "nilai_kinerja BETWEEN 1 AND 5",
            name="ck_master_performance_scores_nilai_kinerja",
        ),
    )

    op.create_table(
        "master_leaves",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=True),
        sa.Column("jenis_cuti", sa.String(length=10), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_master_leaves"),
        sa.UniqueConstraint("periode", "nip", "jenis_cuti", name="uq_master_leaves_periode"),
    )

    op.create_table(
        "master_disciplinary_actions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=True),
        sa.Column("tingkat_hukuman", sa.SmallInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_disciplinary_actions"),
        sa.UniqueConstraint(
            "periode",
            "nip",
            name="uq_master_disciplinary_actions_periode",
        ),
        sa.CheckConstraint(
            "tingkat_hukuman BETWEEN 1 AND 3",
            name="ck_master_disciplinary_actions_tingkat_hukuman",
        ),
    )

    op.create_table(
        "master_nrb",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=True),
        sa.Column("nilai_nrb", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_master_nrb"),
        sa.UniqueConstraint("periode", "nip", name="uq_master_nrb_periode"),
    )

    op.create_table(
        "master_period_flags",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("flag_type", sa.String(length=40), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_period_flags"),
        sa.UniqueConstraint(
            "periode",
            "flag_type",
            "nip",
            name="uq_master_period_flags_periode",
        ),
    )

    # ------------------------------------------------------------------
    # 3. PTKP Tahunan & Hard-Lock Coretax
    # ------------------------------------------------------------------
    op.create_table(
        "ptkp_annual_locks",
        sa.Column("tahun", sa.Integer(), nullable=False),
        sa.Column("is_locked", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.Column(
            "statement_accepted",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=True,
        ),
        sa.Column("locked_by", sa.Integer(), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["locked_by"],
            ["users.id"],
            name="fk_ptkp_annual_locks_locked_by",
        ),
        sa.PrimaryKeyConstraint("tahun", name="pk_ptkp_annual_locks"),
    )

    op.create_table(
        "master_ptkp_annual",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tahun", sa.Integer(), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=False),
        sa.Column("status_kawin", sa.String(length=5), nullable=False),
        sa.Column("jumlah_tanggungan", sa.SmallInteger(), nullable=False),
        sa.Column("ter_category", sa.String(length=1), nullable=False),
        sa.Column(
            "is_midyear_addition",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=True,
        ),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_master_ptkp_annual_created_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_master_ptkp_annual"),
        sa.UniqueConstraint("tahun", "nip", name="uq_master_ptkp_annual_tahun"),
        sa.CheckConstraint("status_kawin IN ('TK','K')", name="ck_master_ptkp_annual_status_kawin"),
        sa.CheckConstraint(
            "jumlah_tanggungan BETWEEN 0 AND 3",
            name="ck_master_ptkp_annual_jumlah_tanggungan",
        ),
        sa.CheckConstraint(
            "ter_category IN ('A','B','C')",
            name="ck_master_ptkp_annual_ter_category",
        ),
    )

    # ------------------------------------------------------------------
    # 4. Master Khusus PPh 21 Final (Plt/Plh/Pj, Tubel, Penugasan)
    # ------------------------------------------------------------------
    op.create_table(
        "master_special_final_tpp",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("kategori", sa.String(length=30), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=False),
        sa.Column("jabatan_definitif", sa.String(length=200), nullable=True),
        sa.Column("jabatan_dirangkap", sa.String(length=200), nullable=True),
        sa.Column("tgl_mulai", sa.Date(), nullable=True),
        sa.Column("tgl_selesai", sa.Date(), nullable=True),
        sa.Column("tpp_bk", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("tpp_pk", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("tpp_kk", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("tpp_kp", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column("pot_nrb", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "tarif_pph_final",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "pph21_final",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "tpp_diterima",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("nomor_rekening", sa.String(length=50), nullable=True),
        sa.Column("npwp", sa.String(length=30), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_master_special_final_tpp_created_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_master_special_final_tpp"),
        sa.CheckConstraint(
            "kategori IN ('PLT_PLH_PJ','TUBEL_BEASISWA','PENUGASAN')",
            name="ck_master_special_final_tpp_kategori",
        ),
    )


def downgrade() -> None:
    op.drop_table("master_special_final_tpp")
    op.drop_table("master_ptkp_annual")
    op.drop_table("ptkp_annual_locks")
    op.drop_table("master_period_flags")
    op.drop_table("master_nrb")
    op.drop_table("master_disciplinary_actions")
    op.drop_table("master_leaves")
    op.drop_table("master_performance_scores")
    op.drop_table("master_salaries")
    op.drop_table("master_tpp_recipients")
