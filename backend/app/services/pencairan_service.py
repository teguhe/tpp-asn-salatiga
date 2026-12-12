"""Service Penetapan Pencairan TPP & Outbound REST API.

Aturan kunci (`prd.md` §5.3 & `agents.md` §1.3):
- Alur 2 tahap: pilih riwayat pengajuan → Select All/Partial + pernyataan.
- Anti-pencairan ganda: 1 NIP hanya boleh 1 penetapan aktif per periode
  (dijaga partial unique index `uq_active_pencairan_periode_nip`).
- Snapshot immutable: data API tidak berubah bila master diubah.
- Auto-lock pengajuan setelah penetapan.
- Revoke hanya Super Admin/Admin Utama + notifikasi Telegram.
- Outbound API HANYA membaca `pencairan_approval_items.is_active_approved = TRUE`.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models.master_data import MasterTppRecipient
from app.models.pencairan import PencairanApproval, PencairanApprovalItem
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.user import User
from app.schemas.pencairan import (
    ApproveRequest,
    ExternalPencairanItem,
    ExternalPencairanItemsResponse,
    ExternalPencairanSummaryResponse,
    ExternalPencairanSummaryRow,
    PencairanApprovalDetailResponse,
    PencairanApprovalResponse,
    PencairanHistoryOption,
    PencairanItemResponse,
)
from app.services.pengajuan_service import ensure_unit_access
from app.services.settings_service import get_telegram_config
from app.services.tax_engine import quantize_money
from app.services.telegram import send_alert

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
CRITERIA_KEYS: tuple[str, ...] = (
    "beban_kerja",
    "prestasi_kerja",
    "kondisi_kerja",
    "kelangkaan_profesi",
)
STATUS_APPROVED = "APPROVED"
STATUS_REVOKED = "REVOKED"


# ======================================================================
# Helper murni (mudah diuji tanpa database)
# ======================================================================
def build_nomor_penetapan(periode: str, unit_id: str, sequence: int) -> str:
    """Format nomor penetapan: `CAIR/2026-11/DISKOMINFO/001`."""
    return f"CAIR/{periode}/{unit_id.strip().upper()}/{max(1, sequence):03d}"


def split_criteria(
    snapshot: Any,
    total: Decimal,
) -> dict[str, Decimal]:
    """Bagi TPP diperhitungkan ke 4 kriteria berdasarkan snapshot.

    Bila snapshot tidak tersedia/rusak, seluruh nominal dialokasikan ke
    Beban Kerja agar total tetap konsisten.
    """
    fallback = {key: (total if key == "beban_kerja" else ZERO) for key in CRITERIA_KEYS}

    if not isinstance(snapshot, dict):
        return fallback

    pagu = snapshot.get("pagu_kriteria")

    if not isinstance(pagu, dict):
        return fallback

    try:
        persen = Decimal(str(snapshot.get("persen_tpp", "100")))
    except (ValueError, ArithmeticError):
        persen = Decimal("100")

    result: dict[str, Decimal] = {}

    for key in CRITERIA_KEYS:
        try:
            value = Decimal(str(pagu.get(key, "0")))
        except (ValueError, ArithmeticError):
            value = ZERO

        result[key] = quantize_money(value * persen / Decimal("100"))

    # Koreksi pembulatan agar jumlah kriteria = total.
    diff = quantize_money(total - sum(result.values(), ZERO))

    if diff != ZERO:
        result["beban_kerja"] = quantize_money(result["beban_kerja"] + diff)

    return result


def compute_approval_totals(details: Sequence[PengajuanDetail]) -> dict[str, Decimal | int]:
    """Agregat total penetapan dari baris detail."""
    return {
        "total_pegawai": len(details),
        "total_bruto": quantize_money(sum((d.tpp_diperhitungkan for d in details), ZERO)),
        "total_pph21": quantize_money(
            sum((d.pph21_tpp + d.pph21_final_jaspel for d in details), ZERO),
        ),
        "total_bpjs_ppu": quantize_money(sum((d.bpjs_ppu_1pct for d in details), ZERO)),
        "total_bpjs_apbd": quantize_money(sum((d.bpjs_apbd_4pct for d in details), ZERO)),
        "total_diterima": quantize_money(sum((d.tpp_diterima for d in details), ZERO)),
    }


def find_duplicate_nips(approved_nips: set[str], requested_nips: Sequence[str]) -> list[str]:
    """NIP yang sudah memiliki penetapan aktif (anti-pencairan ganda)."""
    return sorted({nip for nip in requested_nips if nip in approved_nips})


def build_history_label(periode: str, batch_no: int, jenis_pengajuan: str) -> str:
    """Label dropdown riwayat pengajuan."""
    return f"Batch #{batch_no} ({jenis_pengajuan}) — {periode}"


# ======================================================================
# Tahap 1 — Riwayat pengajuan
# ======================================================================
async def history_options(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str,
    actor: User,
) -> list[PencairanHistoryOption]:
    """Riwayat pengajuan OPD yang sudah dihitung + status penetapan per NIP."""
    ensure_unit_access(actor, unit_id)

    masters = list(
        (
            await db.execute(
                select(PengajuanMaster)
                .where(
                    PengajuanMaster.periode == periode,
                    PengajuanMaster.unit_id == unit_id,
                )
                .order_by(PengajuanMaster.batch_no),
            )
        )
        .scalars()
        .all(),
    )

    if not masters:
        return []

    master_ids = [master.id for master in masters]
    stats_rows = (
        await db.execute(
            select(
                PengajuanDetail.id_pengajuan,
                func.count().label("jumlah"),
                func.max(PengajuanDetail.calculated_at).label("calculated_at"),
                func.coalesce(func.sum(PengajuanDetail.tpp_diperhitungkan), 0).label("bruto"),
            )
            .where(PengajuanDetail.id_pengajuan.in_(master_ids))
            .group_by(PengajuanDetail.id_pengajuan),
        )
    ).all()
    stats = {row.id_pengajuan: row for row in stats_rows}

    detail_rows = (
        await db.execute(
            select(PengajuanDetail.id, PengajuanDetail.id_pengajuan).where(
                PengajuanDetail.id_pengajuan.in_(master_ids),
            ),
        )
    ).all()
    detail_to_master = {row.id: row.id_pengajuan for row in detail_rows}

    approved_detail_ids = set(
        (
            await db.execute(
                select(PencairanApprovalItem.id_pengajuan_detail).where(
                    PencairanApprovalItem.periode == periode,
                    PencairanApprovalItem.is_active_approved.is_(True),
                ),
            )
        )
        .scalars()
        .all(),
    )
    approved_per_master: dict[int, int] = {}

    for detail_id in approved_detail_ids:
        master_id = detail_to_master.get(detail_id)

        if master_id is not None:
            approved_per_master[master_id] = approved_per_master.get(master_id, 0) + 1

    options: list[PencairanHistoryOption] = []

    for master in masters:
        stat = stats.get(master.id)

        if stat is None or stat.calculated_at is None:
            continue

        jumlah = int(stat.jumlah)
        sudah = approved_per_master.get(master.id, 0)

        options.append(
            PencairanHistoryOption(
                id_pengajuan=master.id,
                periode=master.periode,
                unit_id=master.unit_id,
                batch_no=master.batch_no,
                jenis_pengajuan=master.jenis_pengajuan,  # type: ignore[arg-type]
                jumlah_pegawai=jumlah,
                sudah_ditetapkan=sudah,
                belum_ditetapkan=max(0, jumlah - sudah),
                total_bruto=quantize_money(Decimal(str(stat.bruto))),
                calculated_at=stat.calculated_at,
                label=build_history_label(
                    master.periode,
                    master.batch_no,
                    master.jenis_pengajuan,
                ),
            ),
        )

    return options


# ======================================================================
# Tahap 2 — Approve
# ======================================================================
async def approve_pencairan(
    db: AsyncSession,
    *,
    payload: ApproveRequest,
    actor: User,
) -> tuple[PencairanApproval, list[PencairanApprovalItem]]:
    """Tetapkan pencairan (snapshot immutable + auto-lock)."""
    master = await db.get(PengajuanMaster, payload.id_pengajuan)

    if master is None:
        raise NotFoundError("Pengajuan tidak ditemukan.")

    ensure_unit_access(actor, master.unit_id)

    details = list(
        (
            await db.execute(
                select(PengajuanDetail).where(
                    PengajuanDetail.id.in_(payload.detail_ids),
                    PengajuanDetail.id_pengajuan == master.id,
                ),
            )
        )
        .scalars()
        .all(),
    )

    if len(details) != len(set(payload.detail_ids)):
        raise NotFoundError("Sebagian detail pengajuan tidak ditemukan pada pengajuan ini.")

    belum_dihitung = [detail.nip for detail in details if detail.calculated_at is None]

    if belum_dihitung:
        raise BadRequestError(
            "Sebagian baris belum dihitung (Proses Hitung). Hitung terlebih dahulu: "
            + ", ".join(belum_dihitung[:10]),
        )

    nips = [detail.nip for detail in details]

    approved_nips = set(
        (
            await db.execute(
                select(PencairanApprovalItem.nip).where(
                    PencairanApprovalItem.periode == master.periode,
                    PencairanApprovalItem.is_active_approved.is_(True),
                    PencairanApprovalItem.nip.in_(nips),
                ),
            )
        )
        .scalars()
        .all(),
    )

    duplicates = find_duplicate_nips(approved_nips, nips)

    if duplicates:
        raise ConflictError(
            "NIP berikut sudah ditetapkan cair pada periode ini (anti-pencairan ganda): "
            + ", ".join(duplicates[:20]),
        )

    if payload.nomor_penetapan:
        nomor_penetapan = payload.nomor_penetapan.strip()
    else:
        existing_count = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(PencairanApproval)
                    .where(
                        PencairanApproval.periode == master.periode,
                        PencairanApproval.unit_id == master.unit_id,
                    ),
                )
            ).scalar_one(),
        )
        nomor_penetapan = build_nomor_penetapan(
            master.periode,
            master.unit_id,
            existing_count + 1,
        )

    recipients = {
        row.nip: row
        for row in (
            await db.execute(
                select(MasterTppRecipient).where(
                    MasterTppRecipient.periode == master.periode,
                    MasterTppRecipient.nip.in_(nips),
                ),
            )
        )
        .scalars()
        .all()
    }

    totals = compute_approval_totals(details)

    approval = PencairanApproval(
        periode=master.periode,
        unit_id=master.unit_id,
        id_pengajuan=master.id,
        nomor_penetapan=nomor_penetapan,
        total_pegawai=int(totals["total_pegawai"]),
        total_bruto=Decimal(str(totals["total_bruto"])),
        total_pph21=Decimal(str(totals["total_pph21"])),
        total_bpjs_ppu=Decimal(str(totals["total_bpjs_ppu"])),
        total_bpjs_apbd=Decimal(str(totals["total_bpjs_apbd"])),
        total_diterima=Decimal(str(totals["total_diterima"])),
        statement_accepted=True,
        status=STATUS_APPROVED,
        approved_by=actor.id,
    )
    db.add(approval)
    await db.flush()

    items: list[PencairanApprovalItem] = []

    for detail in details:
        recipient = recipients.get(detail.nip)
        criteria = split_criteria(detail.calc_snapshot, detail.tpp_diperhitungkan)

        item = PencairanApprovalItem(
            approval_id=approval.id,
            id_pengajuan_detail=detail.id,
            periode=master.periode,
            unit_id=master.unit_id,
            nip=detail.nip,
            nama=recipient.nama if recipient else detail.nip,
            jenis_asn=(recipient.jenis_asn if recipient else "PNS"),
            nomor_rekening=recipient.nomor_rekening if recipient else None,
            npwp=recipient.npwp if recipient else None,
            tpp_bruto=detail.tpp_diperhitungkan,
            tpp_beban_kerja=criteria["beban_kerja"],
            tpp_prestasi_kerja=criteria["prestasi_kerja"],
            tpp_kondisi_kerja=criteria["kondisi_kerja"],
            tpp_kelangkaan_profesi=criteria["kelangkaan_profesi"],
            jasa_pelayanan=detail.jasa_pelayanan,
            pph21_tpp=detail.pph21_tpp,
            pph21_final_jaspel=detail.pph21_final_jaspel,
            bpjs_ppu_1pct=detail.bpjs_ppu_1pct,
            bpjs_apbd_4pct=detail.bpjs_apbd_4pct,
            tpp_diterima=detail.tpp_diterima,
            is_active_approved=True,
        )
        db.add(item)
        items.append(item)

    # Auto-lock pengajuan setelah penetapan.
    master.status_lock = True

    await db.flush()

    logger.warning(
        "Penetapan pencairan %s: %s ASN oleh %s",
        nomor_penetapan,
        len(items),
        actor.email,
    )

    return approval, items


# ======================================================================
# Riwayat & detail penetapan
# ======================================================================
async def list_approvals(
    db: AsyncSession,
    *,
    periode: str | None = None,
    unit_id: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[PencairanApproval], int]:
    """Daftar penetapan pencairan (filter & paginasi)."""
    conditions = []

    if periode:
        conditions.append(PencairanApproval.periode == periode)

    if unit_id:
        conditions.append(PencairanApproval.unit_id == unit_id)

    if status:
        conditions.append(PencairanApproval.status == status)

    count_query = select(func.count()).select_from(PencairanApproval)

    if conditions:
        count_query = count_query.where(*conditions)

    total = int((await db.execute(count_query)).scalar_one())

    query = (
        select(PencairanApproval)
        .order_by(PencairanApproval.approved_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    if conditions:
        query = query.where(*conditions)

    return list((await db.execute(query)).scalars().all()), total


async def approved_nips(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None = None,
) -> list[str]:
    """NIP yang sudah ditetapkan cair (aktif) pada satu periode/OPD."""
    query = select(PencairanApprovalItem.nip).where(
        PencairanApprovalItem.periode == periode,
        PencairanApprovalItem.is_active_approved.is_(True),
    )

    if unit_id:
        query = query.where(PencairanApprovalItem.unit_id == unit_id)

    return sorted(set((await db.execute(query)).scalars().all()))


async def get_approval_detail(
    db: AsyncSession,
    *,
    approval_id: int,
) -> PencairanApprovalDetailResponse:
    """Detail penetapan beserta seluruh snapshot item."""
    approval = await db.get(PencairanApproval, approval_id)

    if approval is None:
        raise NotFoundError("Penetapan pencairan tidak ditemukan.")

    items = list(
        (
            await db.execute(
                select(PencairanApprovalItem)
                .where(PencairanApprovalItem.approval_id == approval_id)
                .order_by(PencairanApprovalItem.nip),
            )
        )
        .scalars()
        .all(),
    )

    return PencairanApprovalDetailResponse(
        **PencairanApprovalResponse.model_validate(approval).model_dump(),
        items=[PencairanItemResponse.model_validate(item) for item in items],
    )


# ======================================================================
# Revoke
# ======================================================================
async def revoke_pencairan(
    db: AsyncSession,
    *,
    approval_id: int,
    reason: str,
    actor: User,
) -> PencairanApproval:
    """Batalkan penetapan pencairan (Super Admin/Admin Utama) + alert Telegram."""
    approval = await db.get(PencairanApproval, approval_id)

    if approval is None:
        raise NotFoundError("Penetapan pencairan tidak ditemukan.")

    if approval.status != STATUS_APPROVED:
        raise ConflictError("Penetapan pencairan sudah berstatus REVOKED.")

    approval.status = STATUS_REVOKED
    approval.revoked_by = actor.id
    approval.revoked_at = datetime.now(UTC)
    approval.revoke_reason = reason

    items = list(
        (
            await db.execute(
                select(PencairanApprovalItem).where(
                    PencairanApprovalItem.approval_id == approval.id,
                ),
            )
        )
        .scalars()
        .all(),
    )

    for item in items:
        item.is_active_approved = False

    await db.flush()

    try:
        config = await get_telegram_config(db)
        await send_alert(
            bot_token=config.get("bot_token"),
            chat_id=config.get("chat_id"),
            enabled=bool(config.get("enabled", False)),
            event="PENETAPAN_PENCAIRAN_DIBATALKAN",
            detail=(
                f"Nomor <b>{approval.nomor_penetapan}</b> periode "
                f"<b>{approval.periode}</b> OPD <b>{approval.unit_id}</b> dibatalkan.\n"
                f"Alasan: {reason}"
            ),
            actor=actor.email,
        )
    except Exception:  # noqa: BLE001 - notifikasi tidak boleh menggagalkan transaksi
        logger.exception("Gagal mengirim notifikasi Telegram revoke pencairan.")

    logger.warning(
        "Penetapan pencairan %s di-revoke oleh %s: %s",
        approval.nomor_penetapan,
        actor.email,
        reason,
    )

    return approval


# ======================================================================
# Outbound REST API (WAJIB hanya baca is_active_approved = TRUE)
# ======================================================================
def _external_filters(periode: str, unit_id: str | None) -> list[Any]:
    """Filter wajib Outbound API (hanya data APPROVED & aktif)."""
    filters: list[Any] = [
        PencairanApprovalItem.periode == periode,
        PencairanApprovalItem.is_active_approved.is_(True),
        PencairanApproval.status == STATUS_APPROVED,
    ]

    if unit_id:
        filters.append(PencairanApprovalItem.unit_id == unit_id)

    return filters


async def external_summary(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None = None,
) -> ExternalPencairanSummaryResponse:
    """Rekap nominal pencairan resmi per OPD & jenis ASN."""
    rows = (
        await db.execute(
            select(
                PencairanApprovalItem.unit_id,
                PencairanApprovalItem.jenis_asn,
                func.count().label("jumlah"),
                func.coalesce(func.sum(PencairanApprovalItem.tpp_bruto), 0).label("bruto"),
                func.coalesce(
                    func.sum(
                        PencairanApprovalItem.pph21_tpp
                        + PencairanApprovalItem.pph21_final_jaspel,
                    ),
                    0,
                ).label("pph21"),
                func.coalesce(func.sum(PencairanApprovalItem.bpjs_ppu_1pct), 0).label("bpjs_ppu"),
                func.coalesce(func.sum(PencairanApprovalItem.bpjs_apbd_4pct), 0).label("bpjs_apbd"),
                func.coalesce(func.sum(PencairanApprovalItem.tpp_diterima), 0).label("diterima"),
            )
            .join(PencairanApproval, PencairanApprovalItem.approval_id == PencairanApproval.id)
            .where(*_external_filters(periode, unit_id))
            .group_by(PencairanApprovalItem.unit_id, PencairanApprovalItem.jenis_asn)
            .order_by(PencairanApprovalItem.unit_id, PencairanApprovalItem.jenis_asn),
        )
    ).all()

    data = [
        ExternalPencairanSummaryRow(
            unit_id=row.unit_id,
            jenis_asn=row.jenis_asn,
            jumlah=int(row.jumlah),
            total_bruto=quantize_money(Decimal(str(row.bruto))),
            total_pph21=quantize_money(Decimal(str(row.pph21))),
            total_bpjs_ppu=quantize_money(Decimal(str(row.bpjs_ppu))),
            total_bpjs_apbd=quantize_money(Decimal(str(row.bpjs_apbd))),
            total_diterima=quantize_money(Decimal(str(row.diterima))),
        )
        for row in rows
    ]

    return ExternalPencairanSummaryResponse(
        periode=periode,
        generated_at=datetime.now(UTC),
        total_records=sum(item.jumlah for item in data),
        total_bruto=quantize_money(sum((item.total_bruto for item in data), ZERO)),
        total_pph21=quantize_money(sum((item.total_pph21 for item in data), ZERO)),
        total_bpjs_ppu=quantize_money(sum((item.total_bpjs_ppu for item in data), ZERO)),
        total_bpjs_apbd=quantize_money(sum((item.total_bpjs_apbd for item in data), ZERO)),
        total_diterima=quantize_money(sum((item.total_diterima for item in data), ZERO)),
        data=data,
    )


async def external_items(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None = None,
    nip: str | None = None,
) -> ExternalPencairanItemsResponse:
    """Rincian snapshot ASN yang telah ditetapkan Admin OPD."""
    filters = _external_filters(periode, unit_id)

    if nip:
        filters.append(PencairanApprovalItem.nip == nip.strip())

    rows = (
        await db.execute(
            select(
                PencairanApproval.nomor_penetapan,
                PencairanApproval.approved_at,
                User.email.label("approved_by_email"),
                PencairanApprovalItem,
            )
            .join(PencairanApproval, PencairanApprovalItem.approval_id == PencairanApproval.id)
            .outerjoin(User, PencairanApproval.approved_by == User.id)
            .where(*filters)
            .order_by(PencairanApprovalItem.unit_id, PencairanApprovalItem.nip),
        )
    ).all()

    data = [
        ExternalPencairanItem(
            nomor_penetapan=row.nomor_penetapan,
            unit_id=row.PencairanApprovalItem.unit_id,
            nip=row.PencairanApprovalItem.nip,
            nama=row.PencairanApprovalItem.nama,
            jenis_asn=row.PencairanApprovalItem.jenis_asn,
            nomor_rekening=row.PencairanApprovalItem.nomor_rekening,
            npwp=row.PencairanApprovalItem.npwp,
            tpp_bruto=quantize_money(row.PencairanApprovalItem.tpp_bruto),
            rincian_kriteria={
                "beban_kerja": quantize_money(row.PencairanApprovalItem.tpp_beban_kerja),
                "prestasi_kerja": quantize_money(row.PencairanApprovalItem.tpp_prestasi_kerja),
                "kondisi_kerja": quantize_money(row.PencairanApprovalItem.tpp_kondisi_kerja),
                "kelangkaan_profesi": quantize_money(
                    row.PencairanApprovalItem.tpp_kelangkaan_profesi,
                ),
            },
            jasa_pelayanan=quantize_money(row.PencairanApprovalItem.jasa_pelayanan),
            pph21_tpp=quantize_money(row.PencairanApprovalItem.pph21_tpp),
            pph21_final_jaspel=quantize_money(row.PencairanApprovalItem.pph21_final_jaspel),
            bpjs_ppu_1pct=quantize_money(row.PencairanApprovalItem.bpjs_ppu_1pct),
            bpjs_apbd_4pct=quantize_money(row.PencairanApprovalItem.bpjs_apbd_4pct),
            tpp_diterima=quantize_money(row.PencairanApprovalItem.tpp_diterima),
            approved_by_email=row.approved_by_email,
            approved_at=row.approved_at,
        )
        for row in rows
    ]

    return ExternalPencairanItemsResponse(
        periode=periode,
        generated_at=datetime.now(UTC),
        total_records=len(data),
        data=data,
    )
