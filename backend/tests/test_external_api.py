"""Test connector API Penerima TPP (mode mock & parsing payload)."""

from __future__ import annotations

from datetime import date

import pytest
from app.services.external_tpp_api import ExternalTppApiClient, RecipientRecord
from fastapi.testclient import TestClient


class TestRecipientRecord:
    def test_parse_payload_lengkap(self) -> None:
        record = RecipientRecord.from_payload(
            {
                "nip": " 198501012010011001 ",
                "nama": " Ahmad Fauzi ",
                "unit_id": "DINKES",
                "jenis_asn": "pns",
                "kelas_jabatan": "7",
                "tmt_spmt": "2010-01-01T00:00:00",
                "npwp": None,
                "nomor_rekening": "1023045678",
                "is_active": True,
            },
        )

        assert record.nip == "198501012010011001"
        assert record.nama == "Ahmad Fauzi"
        assert record.jenis_asn == "PNS"
        assert record.kelas_jabatan == 7
        assert record.tmt_spmt == date(2010, 1, 1)

    def test_tmt_tidak_valid_menjadi_none(self) -> None:
        record = RecipientRecord.from_payload(
            {
                "nip": "1",
                "nama": "A",
                "unit_id": "X",
                "kelas_jabatan": 1,
                "tmt_spmt": "bukan-tanggal",
            },
        )

        assert record.tmt_spmt is None

    def test_nilai_default(self) -> None:
        record = RecipientRecord.from_payload({"nip": "1", "nama": "A", "unit_id": "X"})

        assert record.jenis_asn == "PNS"
        assert record.kelas_jabatan == 0
        assert record.is_active is True


class TestExternalTppApiClient:
    @pytest.mark.asyncio
    async def test_mode_mock_mengembalikan_data_contoh(self) -> None:
        client = ExternalTppApiClient(mock_mode=True)
        records = await client.fetch_recipients(periode="2026-12", unit_id="DINKES")

        assert client.is_mock is True
        assert len(records) == 3
        assert {record.unit_id for record in records} == {"DINKES"}
        assert all(record.nip for record in records)

    @pytest.mark.asyncio
    async def test_mode_mock_override_unit(self) -> None:
        client = ExternalTppApiClient(mock_mode=True)
        records = await client.fetch_recipients(periode="2026-12", unit_id="SETDA")

        assert {record.unit_id for record in records} == {"SETDA"}

    @pytest.mark.asyncio
    async def test_url_kosong_pada_mode_live_ditolak(self) -> None:
        from app.core.exceptions import ServiceUnavailableError

        client = ExternalTppApiClient(url="", mock_mode=False)

        with pytest.raises(ServiceUnavailableError):
            await client.fetch_recipients(periode="2026-12")


class TestRecipientOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/masters/recipients",
            "/api/v1/masters/recipients/sync-api",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
