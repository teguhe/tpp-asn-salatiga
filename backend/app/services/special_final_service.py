"""Service Master Khusus PPh 21 Final.

Kategori (`prd.md` §5.1):
- `PLT_PLH_PJ`      : Plt./Plh./Penjabat — PPh Final 20%
- `TUBEL_BEASISWA`  : Tugas Belajar Beasiswa — 50% Basic Kelas 7
- `PENUGASAN`       : PNS Penugasan

Rumus final per baris:
    TPP_Kriteria    = tpp_bk + tpp_pk + tpp_kk + tpp_kp
    PPh21_Final     = Tarif_Final% × TPP_Kriteria
    TPP_Diterima    = TPP_Kriteria − Pot_NRB − PPh21_Final
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.ptkp import MasterSpecialFinalTpp
from app.models.system import MasterTppTariff
from app.models.user import User
from app.schemas.special_final import (
    SpecialFinalCalculateResponse,
    SpecialFinalCreate,
    SpecialFinalUpdate,
)
from app.services.pengajuan_service import ensure_unit_access
from app.services.tax_engine import percent_of, quantize_money

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
DEFAULT_TARIF: dict[str, Decimal] = {
    "PLT_PLH_PJ": Decimal("20.00"),
    "TUBEL_BEASISWA": Decimal("0.00"),
    "PENUGASAN": Decimal("0.00"),
}
CRITERIA_FIELDS: tuple[str, ...] = ("tpp_bk", "tpp_pk", "tpp_kk", "tpp_kp")
TUBEL_BASIC_SHARE = Decimal("0.50")
TUBEL_SOURCE_KELAS = 7


def default_tarif(kategori: str) -> Decimal:
    """Tarif default PPh Final per kategori."""
    return DEFAULT_TARIF.get(kategori.upper(), ZERO)


def compute_special_final(
    *,
    tpp_bk: Decimal,
    tpp_pk: Decimal,
    tpp_kk: Decimal,
    tpp_kp: Decimal,
    pot_nrb: Decimal,
    tarif_pph_final: Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    """Hitung `(TPP_Kriteria, PPh21_Final, TPP_Diterima)` untuk satu baris."""
    kriteria = quantize_money(
        quantize_money(tpp_bk)
        + quantize_money(tpp_pk)
        + quantize_money(tpp_kk)
        + quantize_money(tpp_kp),
    )
    pph_final = quantize_money(percent_of(kriteria, quantize_money(tarif_pph_final)))
    diterima = quantize_money(max(ZERO, kriteria - quantize_money(pot_nrb) - pph_final))

    return kriteria, pph_final, diterima


async def get_row_or_404(db: AsyncSession, row_id: int) -> MasterSpecialFinalTpp:
    """Ambil satu baris atau lempar 404."""
    row = await db.get(MasterSpecialFinalTpp, row_id)

    if row is None:
        raise NotFoundError("Data Master Khusus PPh 21 Final tidak ditemukan.")

    return row


async def list_special_final(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None = None,
    kategori: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[MasterSpecialFinalTpp], int]:
    """Daftar PPh Final dengan filter & paginasi."""
    conditions = [MasterSpecialFinalTpp.periode == periode]

    if unit_id:
        conditions.append(MasterSpecialFinalTpp.unit_id == unit_id)

    if kategori:
        conditions.append(MasterSpecialFinalTpp.kategori == kategori)

    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            MasterSpecialFinalTpp.nip.ilike(pattern)
            | MasterSpecialFinalTpp.nama.ilike(pattern),
        )

    total = int(
        (
            await db.execute(
                select(func.count()).select_from(MasterSpecialFinalTpp).where(*conditions),
            )
        ).scalar_one(),
    )

    items = list(
        (
            await db.execute(
                select(MasterSpecialFinalTpp)
                .where(*conditions)
                .order_by(MasterSpecialFinalTpp.kategori, MasterSpecialFinalTpp.nip)
                .offset((page - 1) * page_size)
                .limit(page_size),
            )
        )
        .scalars()
        .all(),
    )

    return items, total


async def _find_duplicate(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str,
    kategori: str,
    nip: str,
    exclude_id: int | None = None,
) -> int | None:
    query = select(MasterSpecialFinalTpp.id).where(
        MasterSpecialFinalTpp.periode == periode,
        MasterSpecialFinalTpp.unit_id == unit_id,
        MasterSpecialFinalTpp.kategori == kategori,
        MasterSpecialFinalTpp.nip == nip,
    )

    if exclude_id is not None:
        query = query.where(MasterSpecialFinalTpp.id != exclude_id)

    return (await db.execute(query)).scalar_one_or_none()


async def create_special_final(
    db: AsyncSession,
    *,
    payload: SpecialFinalCreate,
    actor: User,
) -> MasterSpecialFinalTpp:
    """Tambah satu baris PPh Final (hitung otomatis)."""
    ensure_unit_access(actor, payload.unit_id)

    if (
        await _find_duplicate(
            db,
            periode=payload.periode,
            unit_id=payload.unit_id,
            kategori=payload.kategori,
            nip=payload.nip,
        )
        is not None
    ):
        raise ConflictError(
            f"NIP {payload.nip} sudah terdaftar pada kategori {payload.kategori} "
            f"periode {payload.periode}.",
        )

    data = payload.model_dump()
    tarif = data.pop("tarif_pph_final", None) or default_tarif(payload.kategori)
    kriteria, pph_final, diterima = compute_special_final(
        tpp_bk=data["tpp_bk"],
        tpp_pk=data["tpp_pk"],
        tpp_kk=data["tpp_kk"],
        tpp_kp=data["tpp_kp"],
        pot_nrb=data["pot_nrb"],
        tarif_pph_final=tarif,
    )

    row = MasterSpecialFinalTpp(
        **data,
        tarif_pph_final=tarif,
        pph21_final=pph_final,
        tpp_diterima=diterima,
        created_by=actor.id,
    )
    db.add(row)
    await db.flush()

    logger.info(
        "PPh final ditambahkan: %s (%s) periode %s — kriteria %s",
        payload.nip,
        payload.kategori,
        payload.periode,
        kriteria,
    )

    return row


async def update_special_final(
    db: AsyncSession,
    *,
    row_id: int,
    payload: SpecialFinalUpdate,
    actor: User,
) -> MasterSpecialFinalTpp:
    """Perbarui sebagian data + hitung ulang PPh Final."""
    row = await get_row_or_404(db, row_id)
    ensure_unit_access(actor, row.unit_id)

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)

    for field_name, value in changes.items():
        setattr(row, field_name, value)

    if not row.tarif_pph_final:
        row.tarif_pph_final = default_tarif(row.kategori)

    _kriteria, pph_final, diterima = compute_special_final(
        tpp_bk=row.tpp_bk,
        tpp_pk=row.tpp_pk,
        tpp_kk=row.tpp_kk,
        tpp_kp=row.tpp_kp,
        pot_nrb=row.pot_nrb,
        tarif_pph_final=row.tarif_pph_final,
    )
    row.pph21_final = pph_final
    row.tpp_diterima = diterima

    await db.flush()

    return row


async def delete_special_final(
    db: AsyncSession,
    *,
    row_id: int,
    actor: User,
) -> MasterSpecialFinalTpp:
    """Hapus satu baris PPh Final."""
    row = await get_row_or_404(db, row_id)
    ensure_unit_access(actor, row.unit_id)
    await db.delete(row)
    await db.flush()

    return row


async def _tubel_basic_amount(
    db: AsyncSession,
    *,
    tahun: int,
    unit_id: str,
    jenis_asn: str = "PNS",
) -> Decimal:
    """Ambil basic_tpp kelas 7 untuk kategori TUBEL (fallback 0)."""
    row = (
        await db.execute(
            select(MasterTppTariff)
            .where(
                MasterTppTariff.tahun == tahun,
                MasterTppTariff.kelas_jabatan == TUBEL_SOURCE_KELAS,
            )
            .order_by(MasterTppTariff.id),
        )
    ).scalars().first()

    if row is None:
        return ZERO

    return quantize_money(percent_of(row.basic_tpp, TUBEL_BASIC_SHARE * Decimal("100")))


async def calculate_period(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str,
    actor: User,
) -> SpecialFinalCalculateResponse:
    """Hitung otomatis seluruh baris PPh Final pada satu periode/OPD."""
    ensure_unit_access(actor, unit_id)

    rows = list(
        (
            await db.execute(
                select(MasterSpecialFinalTpp).where(
                    MasterSpecialFinalTpp.periode == periode,
                    MasterSpecialFinalTpp.unit_id == unit_id,
                ),
            )
        )
        .scalars()
        .all(),
    )

    tahun = int(periode.split("-")[0])
    tubel_basic = await _tubel_basic_amount(db, tahun=tahun, unit_id=unit_id)
    total_kriteria = ZERO
    total_pph = ZERO
    total_diterima = ZERO

    for row in rows:
        if row.kategori == "TUBEL_BEASISWA" and sum(
            (getattr(row, field) for field in CRITERIA_FIELDS),
            ZERO,
        ) == ZERO:
            # 50% Basic Kelas 7 (atribusi ke komponen Beban Kerja).
            row.tpp_bk = tubel_basic

        if not row.tarif_pph_final:
            row.tarif_pph_final = default_tarif(row.kategori)

        kriteria, pph_final, diterima = compute_special_final(
            tpp_bk=row.tpp_bk,
            tpp_pk=row.tpp_pk,
            tpp_kk=row.tpp_kk,
            tpp_kp=row.tpp_kp,
            pot_nrb=row.pot_nrb,
            tarif_pph_final=row.tarif_pph_final,
        )
        row.pph21_final = pph_final
        row.tpp_diterima = diterima
        total_kriteria += kriteria
        total_pph += pph_final
        total_diterima += diterima

    await db.flush()

    logger.info(
        "Hitung PPh final %s/%s: %s baris oleh %s",
        periode,
        unit_id,
        len(rows),
        actor.email,
    )

    return SpecialFinalCalculateResponse(
        processed=len(rows),
        total_kriteria=quantize_money(total_kriteria),
        total_pph21_final=quantize_money(total_pph),
        total_diterima=quantize_money(total_diterima),
    )


async def upsert_import_rows(
    db: AsyncSession,
    *,
    rows: list[dict[str, Any]],
    actor: User,
) -> tuple[int, int]:
    """Import massal (upsert per periode+unit+kategori+nip)."""
    created = 0
    updated = 0

    for row_data in rows:
        periode = str(row_data["periode"])
        unit_id = str(row_data["unit_id"]).strip().upper()
        kategori = str(row_data["kategori"]).strip().upper()
        nip = str(row_data["nip"]).strip()

        existing = (
            await db.execute(
                select(MasterSpecialFinalTpp).where(
                    MasterSpecialFinalTpp.periode == periode,
                    MasterSpecialFinalTpp.unit_id == unit_id,
                    MasterSpecialFinalTpp.kategori == kategori,
                    MasterSpecialFinalTpp.nip == nip,
                ),
            )
        ).scalar_one_or_none()

        tarif = Decimal(str(row_data.get("tarif_pph_final") or default_tarif(kategori)))
        tpp_values = {
            field: quantize_money(Decimal(str(row_data.get(field) or 0)))
            for field in CRITERIA_FIELDS
        }
        pot_nrb = quantize_money(Decimal(str(row_data.get("pot_nrb") or 0)))
        _kriteria, pph_final, diterima = compute_special_final(
            tpp_bk=tpp_values["tpp_bk"],
            tpp_pk=tpp_values["tpp_pk"],
            tpp_kk=tpp_values["tpp_kk"],
            tpp_kp=tpp_values["tpp_kp"],
            pot_nrb=pot_nrb,
            tarif_pph_final=tarif,
        )

        if existing is None:
            row = MasterSpecialFinalTpp(
                periode=periode,
                unit_id=unit_id,
                kategori=kategori,
                nip=nip,
                nama=str(row_data["nama"]).strip(),
                jabatan_definitif=row_data.get("jabatan_definitif"),
                jabatan_dirangkap=row_data.get("jabatan_dirangkap"),
                tgl_mulai=row_data.get("tgl_mulai"),
                tgl_selesai=row_data.get("tgl_selesai"),
                **tpp_values,
                pot_nrb=pot_nrb,
                tarif_pph_final=tarif,
                pph21_final=pph_final,
                tpp_diterima=diterima,
                nomor_rekening=row_data.get("nomor_rekening"),
                npwp=row_data.get("npwp"),
                created_by=actor.id,
            )
            db.add(row)
            created += 1
        else:
            existing.nama = str(row_data["nama"]).strip()
            existing.jabatan_definitif = row_data.get("jabatan_definitif")
            existing.jabatan_dirangkap = row_data.get("jabatan_dirangkap")
            existing.tgl_mulai = row_data.get("tgl_mulai")
            existing.tgl_selesai = row_data.get("tgl_selesai")
            existing.pot_nrb = pot_nrb
            existing.tarif_pph_final = tarif
            existing.pph21_final = pph_final
            existing.tpp_diterima = diterima
            existing.nomor_rekening = row_data.get("nomor_rekening")
            existing.npwp = row_data.get("npwp")

            for field, value in tpp_values.items():
                setattr(existing, field, value)

            updated += 1

    await db.flush()

    return created, updated


def coerce_date(value: Any) -> date | None:
    """Konversi nilai sel menjadi date (tahan string ISO / datetime)."""
    if value is None or value == "":
        return None

    if isinstance(value, date):
        return value

    from datetime import datetime as dt

    try:
        return dt.fromisoformat(str(value).strip()[:10]).date()
    except ValueError:
        return None
