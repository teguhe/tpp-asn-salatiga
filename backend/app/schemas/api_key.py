"""Skema manajemen API Key Outbound & log akses."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ApiScopeLiteral = Literal["tpp:read", "pencairan:read"]


class ApiKeyCreateRequest(BaseModel):
    """Permintaan pembuatan API key baru."""

    owner_email: str = Field(min_length=5, max_length=150)
    label: str = Field(min_length=2, max_length=150)
    scopes: list[ApiScopeLiteral] = Field(
        default_factory=lambda: ["tpp:read", "pencairan:read"],
    )
    expires_at: datetime = Field(description="Wajib di masa depan (UTC).")

    @field_validator("expires_at")
    @classmethod
    def _validate_expiry(cls, value: datetime) -> datetime:
        from datetime import UTC
        from datetime import datetime as dt

        if value.tzinfo is None:
            raise ValueError("expires_at wajib menyertakan zona waktu (UTC).")

        if value <= dt.now(UTC):
            raise ValueError("expires_at harus di masa depan.")

        return value

    @field_validator("owner_email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Format email tidak valid.")

        return value.lower().strip()


class ApiKeyResponse(BaseModel):
    """Representasi API key (tanpa hash/plaintext)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_email: str
    label: str
    key_prefix: str
    scopes: list[str] | None = None
    expires_at: datetime
    is_active: bool
    created_at: datetime | None = None


class ApiKeyCreatedResponse(ApiKeyResponse):
    """Respons pembuatan API key — plaintext hanya muncul SEKALI."""

    raw_key: str = Field(description="Simpan sekarang; tidak dapat ditampilkan ulang.")


class ApiAccessLogResponse(BaseModel):
    """Satu baris log akses Outbound API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    api_key_id: int | None = None
    owner_email: str | None = None
    method: str | None = None
    endpoint: str | None = None
    query_params: str | None = None
    status_code: int | None = None
    ip_address: str | None = None
    duration_ms: int | None = None
    created_at: datetime
