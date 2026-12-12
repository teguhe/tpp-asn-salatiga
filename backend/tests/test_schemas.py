"""Test validasi skema Pydantic (kontrak request)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.schemas.api_key import ApiKeyCreateRequest
from app.schemas.audit import RestoreRequest
from app.schemas.common import PaginationMeta
from app.schemas.settings import MaxPeriodUpdateRequest
from pydantic import ValidationError


class TestPaginationMeta:
    def test_build_menghitung_halaman(self) -> None:
        meta = PaginationMeta.build(page=2, page_size=25, total=120)

        assert meta.total_pages == 5
        assert meta.has_next is True
        assert meta.has_prev is True

    def test_halaman_terakhir(self) -> None:
        meta = PaginationMeta.build(page=5, page_size=25, total=120)

        assert meta.has_next is False
        assert meta.has_prev is True

    def test_data_kosong(self) -> None:
        meta = PaginationMeta.build(page=1, page_size=25, total=0)

        assert meta.total_pages == 0
        assert meta.has_next is False
        assert meta.has_prev is False


class TestMaxPeriod:
    @pytest.mark.parametrize("periode", ["2027-12", "2026-01", "2027-13", "2027-14"])
    def test_valid(self, periode: str) -> None:
        assert MaxPeriodUpdateRequest(max_period=periode).max_period == periode

    @pytest.mark.parametrize("periode", ["2027-15", "2027-00", "2027-1", "abc"])
    def test_invalid(self, periode: str) -> None:
        with pytest.raises(ValidationError):
            MaxPeriodUpdateRequest(max_period=periode)


class TestApiKeyCreate:
    def test_default_scopes(self) -> None:
        request = ApiKeyCreateRequest(
            owner_email="Admin.Opd@Salatiga.go.id",
            label="Integrasi Bank",
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )

        assert request.scopes == ["tpp:read", "pencairan:read"]
        assert request.owner_email == "admin.opd@salatiga.go.id"

    def test_expiry_lampau_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            ApiKeyCreateRequest(
                owner_email="a@b.go.id",
                label="Uji",
                expires_at=datetime.now(UTC) - timedelta(days=1),
            )

    def test_email_invalid_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            ApiKeyCreateRequest(
                owner_email="bukan-email",
                label="Uji",
                expires_at=datetime.now(UTC) + timedelta(days=1),
            )


class TestRestoreRequest:
    def test_nama_file_aman(self) -> None:
        request = RestoreRequest(
            filename="tpp-asn-20261212T010203Z-backup.zip.enc",
            confirmation="restore",
        )

        assert request.confirmation == "RESTORE"

    @pytest.mark.parametrize(
        "filename",
        ["../etc/passwd.zip.enc", "backup.sql", "a/b.zip.enc", "x.zip"],
    )
    def test_nama_file_tidak_aman_ditolak(self, filename: str) -> None:
        with pytest.raises(ValidationError):
            RestoreRequest(filename=filename, confirmation="RESTORE")

    def test_konfirmasi_salah_ditolak(self) -> None:
        with pytest.raises(ValidationError):
            RestoreRequest(
                filename="tpp-asn-20261212T010203Z-backup.zip.enc",
                confirmation="hapus",
            )
