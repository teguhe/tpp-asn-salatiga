"""Service sinkronisasi & pengelolaan Master Penerima TPP."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.master_data import MasterTppRecipient
from app.services.external_tpp_api import RecipientRecord

logger = logging.getLogger(__name__)


async def upsert_recipients(
    db: AsyncSession,
    *,
    periode: str,
    records: list[RecipientRecord],
) -> tuple[int, int]:
    """Sinkronkan hasil Pull API ke `master_tpp_recipients`.

    Returns:
        Tuple `(created, updated)`.
    """
    if not records:
        return 0, 0

    nips = [record.nip for record in records]
    existing_rows = (
        await db.execute(
            select(MasterTppRecipient).where(
                MasterTppRecipient.periode == periode,
                MasterTppRecipient.nip.in_(nips),
            ),
        )
    ).scalars()
    existing = {row.nip: row for row in existing_rows}

    created = 0
    updated = 0

    for record in records:
        row = existing.get(record.nip)

        if row is None:
            row = MasterTppRecipient(periode=periode, nip=record.nip)
            db.add(row)
            created += 1
        else:
            updated += 1

        row.nama = record.nama
        row.unit_id = record.unit_id
        row.jenis_asn = record.jenis_asn
        row.kelas_jabatan = record.kelas_jabatan
        row.golongan = record.golongan
        row.jenis_jabatan = record.jenis_jabatan
        row.nama_jabatan = record.nama_jabatan
        row.tmt_spmt = record.tmt_spmt
        row.npwp = record.npwp
        row.nomor_rekening = record.nomor_rekening
        row.raw_payload = record.raw_payload

    await db.flush()

    logger.info(
        "Sinkronisasi penerima TPP periode=%s: %s baru, %s diperbarui",
        periode,
        created,
        updated,
    )

    return created, updated


async def count_recipients(db: AsyncSession, *, periode: str) -> int:
    """Jumlah penerima TPP pada satu periode."""
    return int(
        (
            await db.execute(
                select(func.count())
                .select_from(MasterTppRecipient)
                .where(MasterTppRecipient.periode == periode),
            )
        ).scalar_one(),
    )


async def list_recipients(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[MasterTppRecipient], int]:
    """Daftar penerima TPP dengan filter & paginasi."""
    conditions = [MasterTppRecipient.periode == periode]

    if unit_id:
        conditions.append(MasterTppRecipient.unit_id == unit_id)

    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            MasterTppRecipient.nip.ilike(pattern) | MasterTppRecipient.nama.ilike(pattern),
        )

    total = int(
        (
            await db.execute(
                select(func.count()).select_from(MasterTppRecipient).where(*conditions),
            )
        ).scalar_one(),
    )

    items = list(
        (
            await db.execute(
                select(MasterTppRecipient)
                .where(*conditions)
                .order_by(MasterTppRecipient.unit_id, MasterTppRecipient.nama)
                .offset((page - 1) * page_size)
                .limit(page_size),
            )
        )
        .scalars()
        .all(),
    )

    return items, total


def recipient_payload(row: MasterTppRecipient) -> dict[str, Any]:
    """Serialisasi ringkas satu penerima (untuk respons API)."""
    return {
        "nip": row.nip,
        "nama": row.nama,
        "unit_id": row.unit_id,
        "jenis_asn": row.jenis_asn,
        "golongan": row.golongan,
        "nama_jabatan": row.nama_jabatan,
        "jenis_jabatan": row.jenis_jabatan,
        "kelas_jabatan": row.kelas_jabatan,
        "tmt_spmt": row.tmt_spmt.isoformat() if row.tmt_spmt else None,
        "npwp": row.npwp,
        "nomor_rekening": row.nomor_rekening,
    }
