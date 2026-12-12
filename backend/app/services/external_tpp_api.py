"""Connector Pull API Penerima TPP (eksternal) dengan mode mock.

Kontrak data mengikuti `prd.md` §5.1: `nip, nama, unit_id, nama_unit,
jenis_asn, golongan, nama_jabatan, jenis_jabatan, kelas_jabatan,
tmt_spmt, npwp, nomor_rekening, is_active`.

Mode mock (`EXTERNAL_TPP_API_MOCK=true`) mengembalikan data contoh
deterministik agar pengembangan lokal tidak bergantung API eksternal.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RecipientRecord:
    """Satu baris penerima TPP hasil Pull API."""

    nip: str
    nama: str
    unit_id: str
    jenis_asn: str
    kelas_jabatan: int
    nama_unit: str | None = None
    golongan: str | None = None
    nama_jabatan: str | None = None
    jenis_jabatan: str | None = None
    tmt_spmt: date | None = None
    npwp: str | None = None
    nomor_rekening: str | None = None
    is_active: bool = True
    raw_payload: dict[str, Any] | None = None

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> RecipientRecord:
        """Bangun record dari payload API (tahan nilai kosong)."""
        tmt_raw = payload.get("tmt_spmt")
        tmt_spmt: date | None = None

        if isinstance(tmt_raw, str) and tmt_raw.strip():
            try:
                tmt_spmt = date.fromisoformat(tmt_raw.strip()[:10])
            except ValueError:
                tmt_spmt = None

        return cls(
            nip=str(payload.get("nip", "")).strip(),
            nama=str(payload.get("nama", "")).strip(),
            unit_id=str(payload.get("unit_id", "")).strip(),
            jenis_asn=str(payload.get("jenis_asn", "PNS")).strip().upper(),
            kelas_jabatan=int(payload.get("kelas_jabatan") or 0),
            nama_unit=payload.get("nama_unit"),
            golongan=payload.get("golongan"),
            nama_jabatan=payload.get("nama_jabatan"),
            jenis_jabatan=payload.get("jenis_jabatan"),
            tmt_spmt=tmt_spmt,
            npwp=payload.get("npwp"),
            nomor_rekening=payload.get("nomor_rekening"),
            is_active=bool(payload.get("is_active", True)),
            raw_payload=payload,
        )


# Data contoh (deterministik) untuk mode mock.
MOCK_RECIPIENTS: tuple[dict[str, Any], ...] = (
    {
        "nip": "198501012010011001",
        "nama": "Ahmad Fauzi, S.Kom.",
        "unit_id": "DINKES",
        "nama_unit": "Dinas Kesehatan",
        "jenis_asn": "PNS",
        "golongan": "III/a",
        "nama_jabatan": "Analis Sistem Informasi",
        "jenis_jabatan": "Fungsional",
        "kelas_jabatan": 7,
        "tmt_spmt": "2010-01-01",
        "npwp": "09.123.456.7-503.000",
        "nomor_rekening": "1023045678",
        "is_active": True,
    },
    {
        "nip": "199003152015032002",
        "nama": "Siti Nurhaliza, S.E.",
        "unit_id": "DINKES",
        "nama_unit": "Dinas Kesehatan",
        "jenis_asn": "PNS",
        "golongan": "III/b",
        "nama_jabatan": "Staf Administrasi",
        "jenis_jabatan": "Pelaksana",
        "kelas_jabatan": 6,
        "tmt_spmt": "2015-03-01",
        "npwp": "09.234.567.8-503.000",
        "nomor_rekening": "1023045679",
        "is_active": True,
    },
    {
        "nip": "199505102019011004",
        "nama": "Dewi Lestari, S.Pd.",
        "unit_id": "DINKES",
        "nama_unit": "Dinas Kesehatan",
        "jenis_asn": "PPPK",
        "golongan": "IX",
        "nama_jabatan": "Guru Ahli Pertama",
        "jenis_jabatan": "PPPK",
        "kelas_jabatan": 7,
        "tmt_spmt": "2019-01-01",
        "npwp": None,
        "nomor_rekening": "1023045680",
        "is_active": True,
    },
)


class ExternalTppApiClient:
    """Klien Pull API Penerima TPP (real HTTP atau mock)."""

    def __init__(
        self,
        *,
        url: str | None = None,
        token: str | None = None,
        timeout: int | None = None,
        mock_mode: bool | None = None,
    ) -> None:
        self._url = url if url is not None else settings.external_tpp_api_url
        self._token = token if token is not None else settings.external_tpp_api_token
        self._timeout = timeout or settings.external_tpp_api_timeout
        self._mock = settings.external_tpp_api_mock if mock_mode is None else mock_mode

    @property
    def is_mock(self) -> bool:
        """True bila klien berjalan pada mode mock."""
        return self._mock

    async def fetch_recipients(
        self,
        *,
        periode: str,
        unit_id: str | None = None,
    ) -> list[RecipientRecord]:
        """Tarik daftar penerima TPP untuk satu periode (opsional per unit)."""
        if self._mock:
            return self._mock_recipients(unit_id=unit_id)

        if not self._url:
            raise ServiceUnavailableError(
                "EXTERNAL_TPP_API_URL belum dikonfigurasi pada `.env`.",
            )

        params: dict[str, str] = {"periode": periode}

        if unit_id:
            params["unit_id"] = unit_id

        headers: dict[str, str] = {"Accept": "application/json"}

        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(self._url, params=params, headers=headers)
                response.raise_for_status()
                payload: Any = response.json()
        except httpx.HTTPStatusError as exc:
            logger.error("API Penerima TPP menolak permintaan: %s", exc.response.text[:300])
            raise ServiceUnavailableError(
                f"API Penerima TPP mengembalikan HTTP {exc.response.status_code}.",
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("Gagal menghubungi API Penerima TPP: %s", exc)
            raise ServiceUnavailableError("Gagal menghubungi API Penerima TPP.") from exc

        records = payload.get("data", payload) if isinstance(payload, dict) else payload

        if not isinstance(records, list):
            raise ServiceUnavailableError("Format respons API Penerima TPP tidak valid.")

        return [
            RecipientRecord.from_payload(item)
            for item in records
            if isinstance(item, dict) and item.get("nip")
        ]

    @staticmethod
    def _mock_recipients(*, unit_id: str | None = None) -> list[RecipientRecord]:
        """Data contoh deterministik untuk pengembangan lokal."""
        target_unit = unit_id or "DINKES"
        records: list[RecipientRecord] = []

        for item in MOCK_RECIPIENTS:
            payload = dict(item)
            payload["unit_id"] = target_unit
            records.append(RecipientRecord.from_payload(payload))

        logger.info(
            "Mode MOCK API Penerima TPP: %s record untuk unit %s",
            len(records),
            target_unit,
        )

        return records


def get_external_tpp_api_client() -> ExternalTppApiClient:
    """Factory klien (memudahkan dependency injection pada test)."""
    return ExternalTppApiClient()


def now_utc() -> datetime:
    """Waktu UTC saat ini (utilitas test)."""
    from datetime import UTC

    return datetime.now(UTC)
