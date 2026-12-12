"""Skema autentikasi & pengguna (RBAC)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

UserRoleLiteral = Literal["super_admin", "admin_utama", "admin_kota", "admin_opd", "audit"]


class GoogleLoginRequest(BaseModel):
    """Payload login Google (Firebase ID token)."""

    id_token: str = Field(
        min_length=8,
        description="Firebase ID token hasil Google Sign-In.",
    )


class UserResponse(BaseModel):
    """DTO pengguna (tanpa data sensitif)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    photo_url: str | None = None
    role: UserRoleLiteral
    unit_id: str | None = None
    custom_permissions: list[str] | None = None
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime | None = None


class TokenResponse(BaseModel):
    """Respons login berhasil."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105 - nilai tipe token OAuth2, bukan rahasia
    expires_in: int
    user: UserResponse


class UserUpdateRequest(BaseModel):
    """Perubahan akun pengguna oleh Super Admin / Admin Utama."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role: UserRoleLiteral | None = None
    unit_id: str | None = Field(default=None, max_length=50)
    custom_permissions: list[str] | None = None
    is_active: bool | None = None


class UserListQuery(BaseModel):
    """Query filter daftar pengguna."""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)
    search: str | None = None
    role: UserRoleLiteral | None = None
    is_active: bool | None = None
    unit_id: str | None = None
