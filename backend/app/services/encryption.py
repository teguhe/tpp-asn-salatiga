"""Enkripsi rahasia (token Telegram) & backup — AES-256-GCM.

Kunci diturunkan dari `APP_MASTER_ENCRYPTION_KEY` (fallback `SECRET_KEY`)
menggunakan SHA-256 sehingga selalu 32 byte (AES-256).
"""

from __future__ import annotations

import base64
import hashlib
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings
from app.core.exceptions import ValidationAppError

NONCE_BYTES = 12


class EncryptionService:
    """Enkripsi/dekripsi autentikasi AES-256-GCM."""

    def __init__(self, seed: str | None = None) -> None:
        raw_seed = (seed or settings.encryption_seed).encode("utf-8")
        self._key = hashlib.sha256(raw_seed).digest()
        self._aesgcm = AESGCM(self._key)

    def encrypt(self, plaintext: str) -> str:
        """Enkripsi string → token base64 URL-safe (nonce + ciphertext)."""
        if not plaintext:
            raise ValidationAppError("Teks yang dienkripsi tidak boleh kosong.")

        nonce = os.urandom(NONCE_BYTES)
        ciphertext = self._aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)

        return base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")

    def decrypt(self, token: str) -> str:
        """Dekripsi token hasil `encrypt`."""
        if not token:
            raise ValidationAppError("Token terenkripsi tidak boleh kosong.")

        try:
            payload = base64.urlsafe_b64decode(token.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ValidationAppError("Format token terenkripsi tidak valid.") from exc

        return self.decrypt_bytes(payload).decode("utf-8")

    # ------------------------------------------------------------------
    # Varian biner (dipakai backup database)
    # ------------------------------------------------------------------
    def encrypt_bytes(self, data: bytes) -> bytes:
        """Enkripsi bytes → nonce + ciphertext."""
        if not data:
            raise ValidationAppError("Data yang dienkripsi tidak boleh kosong.")

        nonce = os.urandom(NONCE_BYTES)

        return nonce + self._aesgcm.encrypt(nonce, data, None)

    def decrypt_bytes(self, data: bytes) -> bytes:
        """Dekripsi bytes hasil `encrypt_bytes`."""
        if len(data) <= NONCE_BYTES:
            raise ValidationAppError("Data terenkripsi terlalu pendek/rusak.")

        nonce, ciphertext = data[:NONCE_BYTES], data[NONCE_BYTES:]

        try:
            return self._aesgcm.decrypt(nonce, ciphertext, None)
        except InvalidTag as exc:
            raise ValidationAppError(
                "Gagal mendekripsi data: kunci enkripsi tidak cocok atau data rusak.",
            ) from exc


@lru_cache
def get_encryption_service() -> EncryptionService:
    """Instance enkripsi global (di-cache)."""
    return EncryptionService()
