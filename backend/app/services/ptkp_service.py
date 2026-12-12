"""Service PTKP Tahunan & Hard-Lock Coretax.

Aturan (`prd.md` §5.1 & `agents.md` §1.3):
- Sebelum dikunci: data boleh diubah/dihapus.
- Setelah dikunci (`ptkp_annual_locks.is_locked = true`): data **read-only**;
  satu-satunya penulisan yang diizinkan adalah **Insert-Only** ASN baru.
- Generate Data & Proses Hitung WAJIB memanggil `ensure_ptkp_locked()`.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.ptkp import MasterPtkpAnnual, PtkpAnnualLock
from app.models.user import User
from app.schemas.ptkp import PtkpAddNewRequest, PtkpAnnualCreate, PtkpAnnualUpdate
from app.services.tax_engine import normalize_dependents, ter_category

logger = logging.getLogger(__name__)


# ======================================================================
# Status & guard
# ======================================================================
async def get_lock(db: AsyncSession, tahun: int) -> PtkpAnnualLock | None:
    """Ambil baris kunci PTKP tahun tertentu (bila ada)."""
    return await db.get(PtkpAnnualLock, tahun)


async def is_locked(db: AsyncSession, tahun: int) -> bool:
    """True bila PTKP tahun tersebut sudah dikunci."""
    lock = await get_lock(db, tahun)

    return bool(lock and lock.is_locked)


async def ensure_ptkp_locked(db: AsyncSession, tahun: int) -> None:
    """Gatekeeper: Generate Data & Proses Hitung wajib PTKP terkunci."""
    if not await is_locked(db, tahun):
        raise BadRequestError(
            f"PTKP tahun {tahun} belum dikunci. Kunci PTKP (Hard-Lock Coretax) "
            "sebelum menjalankan Generate Data / Proses Hitung.",
        )


async def ensure_ptkp_editable(db: AsyncSession, tahun: int) -> None:
    """Tolak perubahan data bila PTKP sudah dikunci (read-only)."""
    if await is_locked(db, tahun):
        raise ConflictError(
            f"PTKP tahun {tahun} sudah dikunci (Hard-Lock Coretax). Data bersifat "
            "read-only; gunakan mode Insert-Only untuk menambah ASN baru.",
        )


async def lock_ptkp(db: AsyncSession, *, tahun: int, actor: User) -> PtkpAnnualLock:
    """Kunci PTKP tahunan (wajib pernyataan Coretax)."""
    lock = await get_lock(db, tahun)

    if lock and lock.is_locked:
        raise ConflictError(f"PTKP tahun {tahun} sudah dikunci.")

    if lock is None:
        lock = PtkpAnnualLock(tahun=tahun)
        db.add(lock)

    lock.is_locked = True
    lock.statement_accepted = True
    lock.locked_by = actor.id
    lock.locked_at = datetime.now(UTC)

    await db.flush()

    logger.warning("PTKP tahun %s DIKUNCI oleh %s", tahun, actor.email)

    return lock


# ======================================================================
# Query
# ======================================================================
async def get_ptkp_or_404(db: AsyncSession, row_id: int) -> MasterPtkpAnnual:
    """Ambil satu baris PTKP atau lempar 404."""
    row = await db.get(MasterPtkpAnnual, row_id)

    if row is None:
        raise NotFoundError("Data PTKP tidak ditemukan.")

    return row


async def list_ptkp(
    db: AsyncSession,
    *,
    tahun: int,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[MasterPtkpAnnual], int]:
    """Daftar PTKP satu tahun dengan filter & paginasi."""
    conditions = [MasterPtkpAnnual.tahun == tahun]

    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            MasterPtkpAnnual.nip.ilike(pattern) | MasterPtkpAnnual.nama.ilike(pattern),
        )

    total = int(
        (
            await db.execute(
                select(func.count()).select_from(MasterPtkpAnnual).where(*conditions),
            )
        ).scalar_one(),
    )

    items = list(
        (
            await db.execute(
                select(MasterPtkpAnnual)
                .where(*conditions)
                .order_by(MasterPtkpAnnual.nama)
                .offset((page - 1) * page_size)
                .limit(page_size),
            )
        )
        .scalars()
        .all(),
    )

    return items, total


async def _get_by_nip(
    db: AsyncSession,
    *,
    tahun: int,
    nip: str,
) -> MasterPtkpAnnual | None:
    """Cari baris PTKP berdasarkan tahun + NIP."""
    return (
        await db.execute(
            select(MasterPtkpAnnual).where(
                MasterPtkpAnnual.tahun == tahun,
                MasterPtkpAnnual.nip == nip,
            ),
        )
    ).scalar_one_or_none()


# ======================================================================
# Mutasi
# ======================================================================
def _build_row(
    *,
    tahun: int,
    nip: str,
    nama: str,
    status_kawin: str,
    jumlah_tanggungan: int,
    created_by: int,
    is_midyear_addition: bool = False,
) -> MasterPtkpAnnual:
    """Bangun model PTKP dengan kategori TER yang diturunkan otomatis."""
    dependents = normalize_dependents(jumlah_tanggungan)

    return MasterPtkpAnnual(
        tahun=tahun,
        nip=nip.strip(),
        nama=nama.strip(),
        status_kawin=status_kawin.upper(),
        jumlah_tanggungan=dependents,
        ter_category=ter_category(status_kawin, dependents),
        is_midyear_addition=is_midyear_addition,
        created_by=created_by,
    )


async def create_row(
    db: AsyncSession,
    *,
    tahun: int,
    payload: PtkpAnnualCreate,
    actor: User,
) -> MasterPtkpAnnual:
    """Tambah satu baris PTKP (ditolak pasca-lock)."""
    await ensure_ptkp_editable(db, tahun)

    if await _get_by_nip(db, tahun=tahun, nip=payload.nip) is not None:
        raise ConflictError(f"NIP {payload.nip} sudah terdaftar pada PTKP {tahun}.")

    row = _build_row(
        tahun=tahun,
        nip=payload.nip,
        nama=payload.nama,
        status_kawin=payload.status_kawin,
        jumlah_tanggungan=payload.jumlah_tanggungan,
        created_by=actor.id,
    )
    db.add(row)
    await db.flush()

    return row


async def add_new_asn(
    db: AsyncSession,
    *,
    tahun: int,
    payload: PtkpAddNewRequest,
    actor: User,
) -> MasterPtkpAnnual:
    """Insert-Only ASN baru (satu-satunya penulisan yang diizinkan pasca-lock)."""
    if await _get_by_nip(db, tahun=tahun, nip=payload.nip) is not None:
        raise ConflictError(
            f"NIP {payload.nip} sudah terdaftar pada PTKP {tahun}. "
            "Mode Insert-Only hanya untuk ASN baru.",
        )

    row = _build_row(
        tahun=tahun,
        nip=payload.nip,
        nama=payload.nama,
        status_kawin=payload.status_kawin,
        jumlah_tanggungan=payload.jumlah_tanggungan,
        created_by=actor.id,
        is_midyear_addition=True,
    )
    db.add(row)
    await db.flush()

    logger.info(
        "Insert-Only PTKP %s: %s (%s) oleh %s",
        tahun,
        payload.nip,
        row.ter_category,
        actor.email,
    )

    return row


async def update_row(
    db: AsyncSession,
    *,
    row_id: int,
    payload: PtkpAnnualUpdate,
    actor: User,
) -> MasterPtkpAnnual:
    """Perbarui data PTKP (ditolak pasca-lock)."""
    row = await get_ptkp_or_404(db, row_id)
    await ensure_ptkp_editable(db, row.tahun)

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    status_kawin = str(changes.get("status_kawin", row.status_kawin))
    dependents = normalize_dependents(
        changes.get("jumlah_tanggungan", row.jumlah_tanggungan),
    )

    if "nama" in changes:
        row.nama = str(changes["nama"]).strip()

    row.status_kawin = status_kawin.upper()
    row.jumlah_tanggungan = dependents
    row.ter_category = ter_category(status_kawin, dependents)

    await db.flush()

    return row


async def delete_row(db: AsyncSession, *, row_id: int, actor: User) -> MasterPtkpAnnual:
    """Hapus data PTKP (ditolak pasca-lock)."""
    row = await get_ptkp_or_404(db, row_id)
    await ensure_ptkp_editable(db, row.tahun)

    await db.delete(row)
    await db.flush()

    logger.warning("PTKP %s NIP %s dihapus oleh %s", row.tahun, row.nip, actor.email)

    return row


async def upsert_import_rows(
    db: AsyncSession,
    *,
    tahun: int,
    rows: list[dict[str, Any]],
    actor: User,
) -> tuple[int, int]:
    """Simpan hasil import PTKP (ditolak pasca-lock).

    Returns:
        Tuple `(created, updated)`.
    """
    await ensure_ptkp_editable(db, tahun)

    created = 0
    updated = 0

    for row_data in rows:
        nip = str(row_data["nip"]).strip()
        existing = await _get_by_nip(db, tahun=tahun, nip=nip)
        status_kawin = str(row_data["status_kawin"]).upper()
        dependents = normalize_dependents(int(row_data["jumlah_tanggungan"]))

        if existing is None:
            db.add(
                _build_row(
                    tahun=tahun,
                    nip=nip,
                    nama=str(row_data["nama"]),
                    status_kawin=status_kawin,
                    jumlah_tanggungan=dependents,
                    created_by=actor.id,
                ),
            )
            created += 1
        else:
            existing.nama = str(row_data["nama"]).strip()
            existing.status_kawin = status_kawin
            existing.jumlah_tanggungan = dependents
            existing.ter_category = ter_category(status_kawin, dependents)
            updated += 1

    await db.flush()

    logger.info(
        "Import PTKP %s: %s baru, %s diperbarui oleh %s",
        tahun,
        created,
        updated,
        actor.email,
    )

    return created, updated
