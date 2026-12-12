"""Skema Audit Trail & Backup."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ActivityLogResponse(BaseModel):
    """Satu baris log aktivitas pengguna."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None = None
    user_email: str | None = None
    role: str | None = None
    action: str
    module: str
    target_id: str | None = None
    details: Any | None = None
    ip_address: str | None = None
    created_at: datetime


class ActivityLogQuery(BaseModel):
    """Filter daftar log aktivitas."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    module: str | None = None
    action: str | None = None
    user_email: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


class BackupRequest(BaseModel):
    """Permintaan backup database terenkripsi."""

    label: str | None = Field(default=None, max_length=120)


class BackupLogResponse(BaseModel):
    """Riwayat backup/restore."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    file_size_bytes: int | None = None
    encryption_algo: str | None = None
    action_type: Literal["BACKUP", "RESTORE"] | None = None
    status: str
    created_at: datetime


class BackupCreatedResponse(BaseModel):
    """Respons backup berhasil."""

    filename: str
    size_bytes: int
    encryption_algo: str
    checksum_sha256: str
    created_at: datetime


class RestoreRequest(BaseModel):
    """Permintaan restore database dari file backup."""

    filename: str = Field(
        min_length=5,
        max_length=255,
        pattern=r"^[A-Za-z0-9._-]+\.zip\.enc$",
        description="Nama file backup (`*.zip.enc`) yang ada di direktori backup server.",
    )
    confirmation: str = Field(
        description="Ketik `RESTORE` untuk mengonfirmasi tindakan destruktif ini.",
    )

    @field_validator("confirmation")
    @classmethod
    def _validate_confirmation(cls, value: str) -> str:
        if value.strip().upper() != "RESTORE":
            raise ValueError("Ketik 'RESTORE' untuk melanjutkan.")

        return value.strip().upper()
