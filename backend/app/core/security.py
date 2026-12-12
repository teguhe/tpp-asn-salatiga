"""Utilitas keamanan: JWT, API Key, dan enkripsi rahasia.

Catatan keamanan:
- API key **tidak pernah** disimpan plaintext; hanya hash SHA-256.
- Perbandingan token/hash memakai `hmac.compare_digest` (anti timing attack).
- Enkripsi memakai AES-256-GCM (authenticated encryption).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError

API_KEY_PREFIX = "tpp"
API_KEY_RANDOM_BYTES = 32
API_KEY_PREFIX_LENGTH = 8


@dataclass(frozen=True, slots=True)
class GeneratedApiKey:
    """Hasil pembuatan API key: plaintext hanya ditampilkan sekali."""

    raw: str
    prefix: str
    hash: str


def generate_api_key() -> GeneratedApiKey:
    """Buat API key baru beserta hash SHA-256 dan prefix tampilan."""
    random_part = secrets.token_urlsafe(API_KEY_RANDOM_BYTES)
    prefix = f"{API_KEY_PREFIX}_{random_part[:API_KEY_PREFIX_LENGTH]}"
    raw = f"{prefix}_{random_part}"

    return GeneratedApiKey(raw=raw, prefix=prefix, hash=hash_api_key(raw))


def hash_api_key(raw_key: str) -> str:
    """Hash SHA-256 (hex) sebuah API key."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def constant_time_equals(left: str, right: str) -> bool:
    """Bandingkan dua string secara konstan-waktu."""
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def create_access_token(
    *,
    user_id: int,
    email: str,
    role: str,
    unit_id: str | None = None,
    expires_minutes: int | None = None,
) -> str:
    """Terbitkan JWT akses aplikasi (HS256)."""
    now = datetime.now(UTC)
    expire_delta = timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "unit_id": unit_id,
        "iss": settings.jwt_issuer,
        "iat": int(now.timestamp()),
        "exp": int((now + expire_delta).timestamp()),
    }

    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Dekode & verifikasi JWT; lempar `UnauthorizedError` bila gagal."""
    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "sub", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Sesi login telah kedaluwarsa.") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Token akses tidak valid.") from exc


def mask_secret(secret_value: str, *, visible: int = 4) -> str:
    """Masking rahasia untuk ditampilkan di UI (mis. `tpp_abc…wxyz`)."""
    if not secret_value:
        return ""

    if len(secret_value) <= visible * 2:
        return "•" * len(secret_value)

    return f"{secret_value[:visible]}…{secret_value[-visible:]}"
