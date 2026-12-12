"""Service Master Besaran TPP bulanan (CRUD + bulk upsert + rekap)."""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.tpp_besaran import MasterTppBesaran
from app.models.user import User
from app.schemas.tpp_besaran import (
    TppBesaranBulkItem,
    TppBesaranCreate,
    TppBesaranSummaryRow,
    TppBesaranUpdate,
)

logger = logging.getLogger(__name__)

NOMINAL_FIELDS: tuple[str, ...] = (
    "beban_kerja",
    "prestasi_kerja",
    "kondisi_kerja",
    "kelangkaan_profesi",
    "tambahan_beban_kerja",
    "tambahan_prestasi_kerja",
    "tambahan_kondisi_kerja",
    "tambahan_kelangkaan_profesi",
)


async def get_besaran_or_404(db: AsyncSession, besaran_id: int) -> MasterTppBesaran:
    """Ambil satu baris besaran atau lempar 404."""
    besaran = await db.get(MasterTppBesaran, besaran_id)

    if besaran is None:
        raise NotFoundError("Besaran TPP tidak ditemukan.")

    return besaran


async def _ensure_unique(
    db: AsyncSession,
    *,
    periode: str,
    kode_opd: str,
    kode_unit: str,
    kode_jabatan: str,
    jenis_jabatan: str,
    exclude_id: int | None = None,
) -> None:
    """Cegah duplikasi kombinasi kunci (periode + OPD + unit + jabatan + jenis)."""
    query = select(MasterTppBesaran.id).where(
        MasterTppBesaran.periode == periode,
        MasterTppBesaran.kode_opd == kode_opd,
        MasterTppBesaran.kode_unit == kode_unit,
        MasterTppBesaran.kode_jabatan == kode_jabatan,
        MasterTppBesaran.jenis_jabatan == jenis_jabatan,
    )

    if exclude_id is not None:
        query = query.where(MasterTppBesaran.id != exclude_id)

    existing = (await db.execute(query)).scalar_one_or_none()

    if existing is not None:
        raise ConflictError(
            f"Besaran untuk {kode_opd}/{kode_unit}/{kode_jabatan} "
            f"({jenis_jabatan}) pada periode {periode} sudah ada.",
        )


async def list_besaran(
    db: AsyncSession,
    *,
    periode: str,
    jenis_jabatan: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[MasterTppBesaran], int]:
    """Daftar besaran TPP pada satu periode dengan filter & paginasi."""
    conditions = [MasterTppBesaran.periode == periode]

    if jenis_jabatan:
        conditions.append(MasterTppBesaran.jenis_jabatan == jenis_jabatan)

    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            MasterTppBesaran.kode_opd.ilike(pattern)
            | MasterTppBesaran.kode_unit.ilike(pattern)
            | MasterTppBesaran.kode_jabatan.ilike(pattern),
        )

    count_query = select(func.count()).select_from(MasterTppBesaran).where(*conditions)
    total = int((await db.execute(count_query)).scalar_one())

    query = (
        select(MasterTppBesaran)
        .where(*conditions)
        .order_by(
            MasterTppBesaran.jenis_jabatan,
            MasterTppBesaran.kode_opd,
            MasterTppBesaran.kode_unit,
            MasterTppBesaran.kode_jabatan,
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items = list((await db.execute(query)).scalars().all())

    return items, total


async def summary_besaran(db: AsyncSession, *, periode: str) -> list[TppBesaranSummaryRow]:
    """Rekap total nominal per jenis jabatan pada satu periode."""
    columns = {
        "jumlah": func.count(MasterTppBesaran.id),
        "total_beban_kerja": func.coalesce(func.sum(MasterTppBesaran.beban_kerja), 0),
        "total_prestasi_kerja": func.coalesce(func.sum(MasterTppBesaran.prestasi_kerja), 0),
        "total_kondisi_kerja": func.coalesce(func.sum(MasterTppBesaran.kondisi_kerja), 0),
        "total_kelangkaan_profesi": func.coalesce(
            func.sum(MasterTppBesaran.kelangkaan_profesi),
            0,
        ),
        "total_tambahan_beban_kerja": func.coalesce(
            func.sum(MasterTppBesaran.tambahan_beban_kerja),
            0,
        ),
        "total_tambahan_prestasi_kerja": func.coalesce(
            func.sum(MasterTppBesaran.tambahan_prestasi_kerja),
            0,
        ),
        "total_tambahan_kondisi_kerja": func.coalesce(
            func.sum(MasterTppBesaran.tambahan_kondisi_kerja),
            0,
        ),
        "total_tambahan_kelangkaan_profesi": func.coalesce(
            func.sum(MasterTppBesaran.tambahan_kelangkaan_profesi),
            0,
        ),
    }

    query = (
        select(MasterTppBesaran.jenis_jabatan, *columns.values())
        .where(MasterTppBesaran.periode == periode)
        .group_by(MasterTppBesaran.jenis_jabatan)
        .order_by(MasterTppBesaran.jenis_jabatan)
    )

    rows = (await db.execute(query)).all()

    result: list[TppBesaranSummaryRow] = []

    for row in rows:
        mapping = dict(zip(["jenis_jabatan", *columns], row, strict=True))  # noqa: C416
        grand_total = sum(
            (Decimal(str(mapping[name])) for name in NOMINAL_FIELDS),
            Decimal("0"),
        )

        result.append(
            TppBesaranSummaryRow(
                jenis_jabatan=mapping["jenis_jabatan"],
                jumlah=int(mapping["jumlah"]),
                total_beban_kerja=Decimal(str(mapping["total_beban_kerja"])),
                total_prestasi_kerja=Decimal(str(mapping["total_prestasi_kerja"])),
                total_kondisi_kerja=Decimal(str(mapping["total_kondisi_kerja"])),
                total_kelangkaan_profesi=Decimal(
                    str(mapping["total_kelangkaan_profesi"]),
                ),
                total_tambahan_beban_kerja=Decimal(
                    str(mapping["total_tambahan_beban_kerja"]),
                ),
                total_tambahan_prestasi_kerja=Decimal(
                    str(mapping["total_tambahan_prestasi_kerja"]),
                ),
                total_tambahan_kondisi_kerja=Decimal(
                    str(mapping["total_tambahan_kondisi_kerja"]),
                ),
                total_tambahan_kelangkaan_profesi=Decimal(
                    str(mapping["total_tambahan_kelangkaan_profesi"]),
                ),
                grand_total=grand_total,
            ),
        )

    # Pastikan ketiga jenis jabatan selalu muncul (nilai nol bila kosong).
    present = {row.jenis_jabatan for row in result}
    empty_template = {
        "jumlah": 0,
        "grand_total": Decimal("0"),
    }

    for jenis in ("STRUKTURAL", "FUNGSIONAL", "PELAKSANA"):
        if jenis in present:
            continue

        result.append(
            TppBesaranSummaryRow(
                jenis_jabatan=jenis,  # type: ignore[arg-type]
                jumlah=empty_template["jumlah"],
                total_beban_kerja=Decimal("0"),
                total_prestasi_kerja=Decimal("0"),
                total_kondisi_kerja=Decimal("0"),
                total_kelangkaan_profesi=Decimal("0"),
                total_tambahan_beban_kerja=Decimal("0"),
                total_tambahan_prestasi_kerja=Decimal("0"),
                total_tambahan_kondisi_kerja=Decimal("0"),
                total_tambahan_kelangkaan_profesi=Decimal("0"),
                grand_total=Decimal("0"),
            ),
        )

    return sorted(result, key=lambda row: row.jenis_jabatan)


async def create_besaran(
    db: AsyncSession,
    *,
    payload: TppBesaranCreate,
    actor: User,
) -> MasterTppBesaran:
    """Tambah satu baris besaran TPP."""
    await _ensure_unique(
        db,
        periode=payload.periode,
        kode_opd=payload.kode_opd,
        kode_unit=payload.kode_unit,
        kode_jabatan=payload.kode_jabatan,
        jenis_jabatan=payload.jenis_jabatan,
    )

    besaran = MasterTppBesaran(
        **payload.model_dump(),
        created_by=actor.id,
        updated_by=actor.id,
    )
    db.add(besaran)
    await db.flush()

    return besaran


async def update_besaran(
    db: AsyncSession,
    *,
    besaran_id: int,
    payload: TppBesaranUpdate,
    actor: User,
) -> MasterTppBesaran:
    """Perbarui sebagian data besaran TPP."""
    besaran = await get_besaran_or_404(db, besaran_id)
    changes: dict[str, Any] = payload.model_dump(exclude_unset=True, exclude_none=True)

    await _ensure_unique(
        db,
        periode=besaran.periode,
        kode_opd=changes.get("kode_opd", besaran.kode_opd),
        kode_unit=changes.get("kode_unit", besaran.kode_unit),
        kode_jabatan=changes.get("kode_jabatan", besaran.kode_jabatan),
        jenis_jabatan=changes.get("jenis_jabatan", besaran.jenis_jabatan),
        exclude_id=besaran.id,
    )

    for field_name, value in changes.items():
        setattr(besaran, field_name, value)

    besaran.updated_by = actor.id
    await db.flush()

    return besaran


async def bulk_upsert(
    db: AsyncSession,
    *,
    items: list[TppBesaranBulkItem],
    actor: User,
) -> tuple[list[MasterTppBesaran], int, int]:
    """Simpan massal (inline edit): update bila `id` ada, upsert by key bila tidak.

    Returns:
        `(models, created_count, updated_count)`.
    """
    models: list[MasterTppBesaran] = []
    created = 0
    updated = 0
    seen_keys: set[tuple[str, str, str, str, str]] = set()

    for item in items:
        key = (
            item.periode,
            item.kode_opd,
            item.kode_unit,
            item.kode_jabatan,
            item.jenis_jabatan,
        )

        if key in seen_keys:
            raise ConflictError(
                f"Baris duplikat pada payload: {'/'.join(key)}. "
                "Gabungkan menjadi satu baris.",
            )

        seen_keys.add(key)

        if item.id is not None:
            besaran = await get_besaran_or_404(db, item.id)
            await _ensure_unique(
                db,
                periode=item.periode,
                kode_opd=item.kode_opd,
                kode_unit=item.kode_unit,
                kode_jabatan=item.kode_jabatan,
                jenis_jabatan=item.jenis_jabatan,
                exclude_id=besaran.id,
            )
            updated += 1
        else:
            existing = (
                await db.execute(
                    select(MasterTppBesaran).where(
                        MasterTppBesaran.periode == item.periode,
                        MasterTppBesaran.kode_opd == item.kode_opd,
                        MasterTppBesaran.kode_unit == item.kode_unit,
                        MasterTppBesaran.kode_jabatan == item.kode_jabatan,
                        MasterTppBesaran.jenis_jabatan == item.jenis_jabatan,
                    ),
                )
            ).scalar_one_or_none()

            if existing is not None:
                besaran = existing
                updated += 1
            else:
                besaran = MasterTppBesaran(
                    periode=item.periode,
                    kode_opd=item.kode_opd,
                    kode_unit=item.kode_unit,
                    kode_jabatan=item.kode_jabatan,
                    jenis_jabatan=item.jenis_jabatan,
                    created_by=actor.id,
                )
                db.add(besaran)
                created += 1

        payload = item.model_dump(exclude={"id"})

        for field_name in NOMINAL_FIELDS:
            setattr(besaran, field_name, payload[field_name])

        besaran.updated_by = actor.id
        models.append(besaran)

    await db.flush()

    return models, created, updated


async def delete_besaran(db: AsyncSession, *, besaran_id: int) -> MasterTppBesaran:
    """Hapus satu baris besaran TPP."""
    besaran = await get_besaran_or_404(db, besaran_id)
    await db.delete(besaran)
    await db.flush()

    return besaran
