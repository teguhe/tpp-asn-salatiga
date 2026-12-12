"""Initial schema â€” identitas, pengaturan, parameter, OPD, dan tarif TPP.

Revision ID: 0001_core
Revises:
Create Date: 2026-12-12

Mencakup tabel: users, system_settings, calculation_parameters, master_opd,
master_tpp_tariffs, master_ter_brackets, master_pph17_brackets.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_core"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Pengguna & Hak Akses
    # ------------------------------------------------------------------
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("firebase_uid", sa.String(length=128), nullable=True),
        sa.Column("email", sa.String(length=150), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("role", sa.String(length=30), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=True),
        sa.Column(
            "custom_permissions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("firebase_uid", name="uq_users_firebase_uid"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint(
            "role IN ('super_admin','admin_utama','admin_kota','admin_opd','audit')",
            name="ck_users_role",
        ),
    )

    # ------------------------------------------------------------------
    # 2. Pengaturan Sistem & Parameter Perhitungan
    # ------------------------------------------------------------------
    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("value_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_encrypted", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name="fk_system_settings_updated_by",
        ),
        sa.PrimaryKeyConstraint("key", name="pk_system_settings"),
    )

    op.create_table(
        "calculation_parameters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("tl1", sa.Numeric(precision=5, scale=2), server_default=sa.text("0.50"), nullable=True),
        sa.Column("tl2", sa.Numeric(precision=5, scale=2), server_default=sa.text("1.25"), nullable=True),
        sa.Column("tl3", sa.Numeric(precision=5, scale=2), server_default=sa.text("1.50"), nullable=True),
        sa.Column("tl4", sa.Numeric(precision=5, scale=2), server_default=sa.text("2.00"), nullable=True),
        sa.Column("psw1", sa.Numeric(precision=5, scale=2), server_default=sa.text("0.50"), nullable=True),
        sa.Column("psw2", sa.Numeric(precision=5, scale=2), server_default=sa.text("1.25"), nullable=True),
        sa.Column("psw3", sa.Numeric(precision=5, scale=2), server_default=sa.text("1.50"), nullable=True),
        sa.Column("psw4", sa.Numeric(precision=5, scale=2), server_default=sa.text("2.00"), nullable=True),
        sa.Column("tmk", sa.Numeric(precision=5, scale=2), server_default=sa.text("3.00"), nullable=True),
        sa.Column(
            "hukdis_ringan",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("25.00"),
            nullable=True,
        ),
        sa.Column(
            "hukdis_sedang",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("25.00"),
            nullable=True,
        ),
        sa.Column(
            "hukdis_berat",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("50.00"),
            nullable=True,
        ),
        sa.Column(
            "cuti_sakit_pct",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("0.00"),
            nullable=True,
        ),
        sa.Column(
            "nrb_pct",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("0.00"),
            nullable=True,
        ),
        sa.Column("is_nrb_active", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.Column("tanggal_aktif_asn", sa.Date(), nullable=False),
        sa.Column(
            "bpjs_max_cap",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("12000000.00"),
            nullable=True,
        ),
        sa.Column(
            "attendance_below_50_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=True,
        ),
        sa.Column(
            "attendance_below_50_tiers",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text(
                '\'[{"max_pct": 40, "deduction_pct": 10.00},'
                ' {"max_pct": 30, "deduction_pct": 20.00}]\'::jsonb'
            ),
            nullable=True,
        ),
        sa.Column(
            "thr_13_policy_pct",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("100.00"),
            nullable=True,
        ),
        sa.Column("is_pph_dtp", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.Column("is_bpjs_exempt", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name="fk_calculation_parameters_updated_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_calculation_parameters"),
        sa.UniqueConstraint("periode", name="uq_calculation_parameters_periode"),
    )

    # ------------------------------------------------------------------
    # 3. Master OPD & Tarif TPP
    # ------------------------------------------------------------------
    op.create_table(
        "master_opd",
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("nama_unit", sa.String(length=200), nullable=False),
        sa.Column("kategori_opd", sa.String(length=30), nullable=False),
        sa.Column(
            "pola_keuangan",
            sa.String(length=30),
            server_default=sa.text("'NON_BLUD'"),
            nullable=True,
        ),
        sa.Column("pa_nama", sa.String(length=150), nullable=True),
        sa.Column("pa_pangkat", sa.String(length=100), nullable=True),
        sa.Column("pa_nip", sa.String(length=30), nullable=True),
        sa.Column("bendahara_nama", sa.String(length=150), nullable=True),
        sa.Column("bendahara_pangkat", sa.String(length=100), nullable=True),
        sa.Column("bendahara_nip", sa.String(length=30), nullable=True),
        sa.PrimaryKeyConstraint("unit_id", name="pk_master_opd"),
        sa.CheckConstraint(
            "kategori_opd IN ('SETDA','INSPEKTORAT','PD_LAINNYA')",
            name="ck_master_opd_kategori_opd",
        ),
        sa.CheckConstraint(
            "pola_keuangan IN ('NON_BLUD','BLUD_PUSKESMAS','BLUD_RSUD')",
            name="ck_master_opd_pola_keuangan",
        ),
    )

    op.create_table(
        "master_tpp_tariffs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tahun", sa.Integer(), nullable=False),
        sa.Column("kategori_opd", sa.String(length=30), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=True),
        sa.Column("jenis_asn", sa.String(length=20), nullable=False),
        sa.Column("jenis_jabatan", sa.String(length=100), nullable=False),
        sa.Column("nama_jabatan_khusus", sa.String(length=200), nullable=True),
        sa.Column("kelas_jabatan", sa.Integer(), nullable=False),
        sa.Column("basic_tpp", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("beban_kerja", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "prestasi_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "kondisi_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "kelangkaan_profesi",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("is_tambahan", sa.Boolean(), server_default=sa.text("false"), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_tpp_tariffs"),
        sa.CheckConstraint(
            "jenis_asn IN ('PNS','PPPK')",
            name="ck_master_tpp_tariffs_jenis_asn",
        ),
    )

    # ------------------------------------------------------------------
    # 4. Tabel tarif pajak (dibutuhkan seeder regulasi 2026)
    # ------------------------------------------------------------------
    op.create_table(
        "master_ter_brackets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tahun", sa.Integer(), nullable=False),
        sa.Column("kategori", sa.String(length=1), nullable=False),
        sa.Column("bruto_min", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("bruto_max", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("tarif_persen", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("sumber", sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_ter_brackets"),
        sa.UniqueConstraint(
            "tahun",
            "kategori",
            "bruto_min",
            name="uq_master_ter_brackets_tahun",
        ),
        sa.CheckConstraint("kategori IN ('A','B','C')", name="ck_master_ter_brackets_kategori"),
    )

    op.create_table(
        "master_pph17_brackets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("tahun", sa.Integer(), nullable=False),
        sa.Column("pkp_min", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("pkp_max", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("tarif_persen", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("sumber", sa.String(length=120), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_master_pph17_brackets"),
        sa.UniqueConstraint("tahun", "pkp_min", name="uq_master_pph17_brackets_tahun"),
    )


def downgrade() -> None:
    op.drop_table("master_pph17_brackets")
    op.drop_table("master_ter_brackets")
    op.drop_table("master_tpp_tariffs")
    op.drop_table("master_opd")
    op.drop_table("calculation_parameters")
    op.drop_table("system_settings")
    op.drop_table("users")
