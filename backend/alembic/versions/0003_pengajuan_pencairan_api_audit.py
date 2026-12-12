"""Pengajuan master-detail, Penetapan Pencairan, API Key, dan Audit Trail.

Revision ID: 0003_pengajuan
Revises: 0002_master
Create Date: 2026-12-12

Mencakup tabel: pengajuan_master, pengajuan_detail, pencairan_approvals,
pencairan_approval_items (+ partial unique index
`uq_active_pencairan_periode_nip`), api_keys, api_access_logs,
activity_logs, backup_logs.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_pengajuan"
down_revision: str | None = "0002_master"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Pengajuan Master (multi-batch) & Detail
    # ------------------------------------------------------------------
    op.create_table(
        "pengajuan_master",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("batch_no", sa.SmallInteger(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "jenis_pengajuan",
            sa.String(length=20),
            server_default=sa.text("'INDUK'"),
            nullable=False,
        ),
        sa.Column("tanggal_pengajuan", sa.Date(), server_default=sa.text("CURRENT_DATE"), nullable=True),
        sa.Column("keterangan", sa.Text(), nullable=True),
        sa.Column("status_lock", sa.Boolean(), server_default=sa.text("false"), nullable=True),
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
            name="fk_pengajuan_master_created_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pengajuan_master"),
        sa.UniqueConstraint("periode", "unit_id", "batch_no", name="uq_pengajuan_batch"),
        sa.CheckConstraint(
            "jenis_pengajuan IN ('INDUK','SUSULAN','REVISI')",
            name="ck_pengajuan_master_jenis_pengajuan",
        ),
    )

    op.create_table(
        "pengajuan_detail",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("id_pengajuan", sa.Integer(), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("tl1", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("tl2", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("tl3", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("tl4", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("psw1", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("psw2", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("psw3", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("psw4", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("tmk", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("hari_kerja", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("hari_hadir", sa.SmallInteger(), server_default=sa.text("0"), nullable=True),
        sa.Column("persentase_kehadiran", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column(
            "potongan_kehadiran_dk_pct",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("0.00"),
            nullable=True,
        ),
        sa.Column(
            "jasa_pelayanan",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("zakat", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "tpp_bruto_awal",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("prk_persen", sa.Numeric(precision=5, scale=2), server_default=sa.text("70.00"), nullable=True),
        sa.Column("dk_persen", sa.Numeric(precision=5, scale=2), server_default=sa.text("30.00"), nullable=True),
        sa.Column(
            "tpp_diperhitungkan",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("pph21_tpp", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "pph21_final_jaspel",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "pph21_kelebihan_bayar",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "bpjs_ppu_1pct",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "bpjs_apbd_4pct",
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
        sa.Column("calc_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["id_pengajuan"],
            ["pengajuan_master.id"],
            name="fk_pengajuan_detail_id_pengajuan",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_pengajuan_detail_created_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pengajuan_detail"),
        sa.UniqueConstraint("id_pengajuan", "nip", name="uq_pengajuan_detail_id_pengajuan"),
    )

    # ------------------------------------------------------------------
    # 2. Penetapan Pencairan TPP (snapshot immutable)
    # ------------------------------------------------------------------
    op.create_table(
        "pencairan_approvals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("id_pengajuan", sa.Integer(), nullable=False),
        sa.Column("nomor_penetapan", sa.String(length=80), nullable=False),
        sa.Column("total_pegawai", sa.Integer(), nullable=False),
        sa.Column("total_bruto", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("total_pph21", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("total_bpjs_ppu", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("total_bpjs_apbd", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("total_diterima", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column(
            "statement_accepted",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'APPROVED'"),
            nullable=False,
        ),
        sa.Column("approved_by", sa.Integer(), nullable=False),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revoked_by", sa.Integer(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
            name="fk_pencairan_approvals_approved_by",
        ),
        sa.ForeignKeyConstraint(
            ["id_pengajuan"],
            ["pengajuan_master.id"],
            name="fk_pencairan_approvals_id_pengajuan",
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by"],
            ["users.id"],
            name="fk_pencairan_approvals_revoked_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pencairan_approvals"),
        sa.UniqueConstraint("nomor_penetapan", name="uq_pencairan_approvals_nomor_penetapan"),
        sa.CheckConstraint("status IN ('APPROVED','REVOKED')", name="ck_pencairan_approvals_status"),
    )

    op.create_table(
        "pencairan_approval_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("approval_id", sa.Integer(), nullable=False),
        sa.Column("id_pengajuan_detail", sa.Integer(), nullable=False),
        sa.Column("periode", sa.String(length=7), nullable=False),
        sa.Column("unit_id", sa.String(length=50), nullable=False),
        sa.Column("nip", sa.String(length=30), nullable=False),
        sa.Column("nama", sa.String(length=150), nullable=False),
        sa.Column("jenis_asn", sa.String(length=20), nullable=False),
        sa.Column("nomor_rekening", sa.String(length=50), nullable=True),
        sa.Column("npwp", sa.String(length=30), nullable=True),
        sa.Column("tpp_bruto", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column(
            "tpp_beban_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "tpp_prestasi_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "tpp_kondisi_kerja",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "tpp_kelangkaan_profesi",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "jasa_pelayanan",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("pph21_tpp", sa.Numeric(precision=15, scale=2), server_default=sa.text("0"), nullable=True),
        sa.Column(
            "pph21_final_jaspel",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "bpjs_ppu_1pct",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column(
            "bpjs_apbd_4pct",
            sa.Numeric(precision=15, scale=2),
            server_default=sa.text("0"),
            nullable=True,
        ),
        sa.Column("tpp_diterima", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column(
            "is_active_approved",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["approval_id"],
            ["pencairan_approvals.id"],
            name="fk_pencairan_approval_items_approval_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_pengajuan_detail"],
            ["pengajuan_detail.id"],
            name="fk_pencairan_approval_items_id_pengajuan_detail",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_pencairan_approval_items"),
    )

    # Partial unique index: 1 NIP hanya boleh 1 penetapan aktif per periode.
    op.create_index(
        "uq_active_pencairan_periode_nip",
        "pencairan_approval_items",
        ["periode", "nip"],
        unique=True,
        postgresql_where=sa.text("is_active_approved = TRUE"),
    )

    # ------------------------------------------------------------------
    # 3. API Key Outbound & Log Akses
    # ------------------------------------------------------------------
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("owner_email", sa.String(length=150), nullable=False),
        sa.Column("label", sa.String(length=150), nullable=False),
        sa.Column("key_prefix", sa.String(length=16), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "scopes",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text('\'["tpp:read","pencairan:read"]\'::jsonb'),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=True),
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
            name="fk_api_keys_created_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_api_keys"),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
    )

    op.create_table(
        "api_access_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("api_key_id", sa.Integer(), nullable=True),
        sa.Column("owner_email", sa.String(length=150), nullable=True),
        sa.Column("method", sa.String(length=10), nullable=True),
        sa.Column("endpoint", sa.String(length=255), nullable=True),
        sa.Column("query_params", sa.Text(), nullable=True),
        sa.Column("status_code", sa.SmallInteger(), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["api_key_id"],
            ["api_keys.id"],
            name="fk_api_access_logs_api_key_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_api_access_logs"),
    )

    # ------------------------------------------------------------------
    # 4. Audit Trail & Backup Log
    # ------------------------------------------------------------------
    op.create_table(
        "activity_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("user_email", sa.String(length=150), nullable=True),
        sa.Column("role", sa.String(length=30), nullable=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("module", sa.String(length=80), nullable=False),
        sa.Column("target_id", sa.String(length=100), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_activity_logs_user_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_activity_logs"),
    )

    op.create_table(
        "backup_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column(
            "encryption_algo",
            sa.String(length=40),
            server_default=sa.text("'AES-256-GCM'"),
            nullable=True,
        ),
        sa.Column("action_type", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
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
            name="fk_backup_logs_created_by",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_backup_logs"),
        sa.CheckConstraint("action_type IN ('BACKUP','RESTORE')", name="ck_backup_logs_action_type"),
    )


def downgrade() -> None:
    op.drop_table("backup_logs")
    op.drop_table("activity_logs")
    op.drop_table("api_access_logs")
    op.drop_table("api_keys")
    op.drop_index("uq_active_pencairan_periode_nip", table_name="pencairan_approval_items")
    op.drop_table("pencairan_approval_items")
    op.drop_table("pencairan_approvals")
    op.drop_table("pengajuan_detail")
    op.drop_table("pengajuan_master")
