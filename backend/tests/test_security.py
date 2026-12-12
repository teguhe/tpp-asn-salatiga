"""Test utilitas keamanan: JWT, API key, masking, dan enkripsi AES-GCM."""

from __future__ import annotations

import pytest
from app.core.exceptions import UnauthorizedError, ValidationAppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_api_key,
    hash_api_key,
    mask_secret,
)
from app.services.encryption import EncryptionService


class TestJwt:
    def test_roundtrip(self) -> None:
        token = create_access_token(
            user_id=42,
            email="a@b.go.id",
            role="admin_opd",
            unit_id="DINKES",
        )
        payload = decode_access_token(token)

        assert payload["sub"] == "42"
        assert payload["email"] == "a@b.go.id"
        assert payload["role"] == "admin_opd"
        assert payload["unit_id"] == "DINKES"
        assert payload["iss"] == "e-tpp-asn-salatiga"

    def test_invalid_token_ditolak(self) -> None:
        with pytest.raises(UnauthorizedError):
            decode_access_token("bukan.token.valid")

    def test_token_kedaluwarsa_ditolak(self) -> None:
        token = create_access_token(
            user_id=1,
            email="x@y.go.id",
            role="audit",
            expires_minutes=-1,
        )

        with pytest.raises(UnauthorizedError):
            decode_access_token(token)


class TestApiKey:
    def test_generate_memiliki_prefix_dan_hash_valid(self) -> None:
        generated = generate_api_key()

        assert generated.raw.startswith("tpp_")
        assert generated.prefix == generated.raw[:12]
        assert len(generated.hash) == 64
        assert generated.hash == hash_api_key(generated.raw)
        assert generated.raw not in generated.hash

    def test_key_berbeda_setiap_pembuatan(self) -> None:
        first = generate_api_key()
        second = generate_api_key()

        assert first.raw != second.raw
        assert first.hash != second.hash

    def test_masking(self) -> None:
        assert mask_secret("tpp_abcdefghijklmnop") == "tpp_…mnop"
        assert mask_secret("") == ""
        assert mask_secret("12345678") == "••••••••"


class TestEncryption:
    def test_roundtrip_string(self) -> None:
        service = EncryptionService(seed="kunci-uji")
        plaintext = "123456789:AAH-bot-token-rahasia"

        token = service.encrypt(plaintext)

        assert token != plaintext
        assert service.decrypt(token) == plaintext

    def test_kunci_berbeda_gagal_dekripsi(self) -> None:
        token = EncryptionService(seed="kunci-a").encrypt("rahasia")

        with pytest.raises(ValidationAppError):
            EncryptionService(seed="kunci-b").decrypt(token)

    def test_roundtrip_bytes(self) -> None:
        service = EncryptionService(seed="kunci-uji")
        data = b"PK\x03\x04data-biner-backup"

        assert service.decrypt_bytes(service.encrypt_bytes(data)) == data

    def test_token_kosong_ditolak(self) -> None:
        with pytest.raises(ValidationAppError):
            EncryptionService(seed="k").encrypt("")

        with pytest.raises(ValidationAppError):
            EncryptionService(seed="k").decrypt("")
