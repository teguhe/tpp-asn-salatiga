"""Service pengajuan TPP: Generate, Lock/Unlock, input OPD, dan Proses Hitung.

Aturan kunci (`prd.md` §5.2 & `agents.md`):
- Generate & Proses Hitung WAJIB memanggil gatekeeper PTKP Hard-Lock.
- Pengajuan terkunci (`status_lock = true`) bersifat read-only.
- Rekonsiliasi Akhir Periode (Pasal 17) mewajibkan seluruh periode
  sebelumnya terkunci; Admin OPD diblokir, Super Admin/Admin Utama dapat
  melanjutkan dengan flag `force_unclosed_prior_periods`.
- Kalkulasi dievaluasi **per baris NIP** (campuran TER & Akhir Periode).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import GLOBAL_SCOPE_ROLES, ensure_period_within_max
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.master_data import (
    MasterDisciplinaryAction,
    MasterLeave,
    MasterNrb,
    MasterPerformanceScore,
    MasterPeriodFlag,
    MasterSalary,
    MasterTppRecipient,
)
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.ptkp import MasterPtkpAnnual
from app.models.system import (
    CalculationParameter,
    MasterOpd,
    MasterPph17Bracket,
    MasterTerBracket,
)
from app.models.tpp_besaran import MasterTppBesaran
from app.models.user import User
from app.schemas.pengajuan import (
    CalculateResponse,
    DetailInputItem,
    GenerateRequest,
    GenerateResponse,
    PengajuanDetailResponse,
    PengajuanMasterResponse,
)
from app.services.calculation_engine import (
    AnnualReconciliation,
    CalculationInput,
    EmployeeContext,
    PeriodParameters,
    PtkpProfile,
    SalaryComponents,
    TppComponents,
    calculate,
)
from app.services.ptkp_service import ensure_ptkp_locked
from app.services.settings_service import get_telegram_config
from app.services.tax_engine import build_pph17_brackets, build_ter_brackets
from app.services.telegram import send_alert

logger = logging.getLogger(__name__)

ZERO = Decimal("0")

# Tipe flag master_period_flags.
FLAG_ASN_DIKECUALIKAN = "ASN_DIKECUALIKAN"
FLAG_TIDAK_MENILAI = "ASN_TIDAK_MENILAI_KINERJA_BAWAHAN"
FLAG_FUNGSIONAL_80 = "FUNGSIONAL_80PCT"
FLAG_CPNS_PPPK_80 = "CPNS_PPPK_80PCT"
FLAG_AKHIR_PERIODE = "AKHIR_PERIODE_PAJAK"

VALID_JENIS_PENGAJUAN = ("INDUK", "SUSULAN", "REVISI")


# ======================================================================
# Helper murni (mudah diuji tanpa database)
# ======================================================================
def normalize_jenis_jabatan(value: str | None) -> str:
    """Petakan jenis jabatan penerima ke 3 kategori besaran TPP."""
    normalized = (value or "").strip().upper()

    if normalized.startswith("STRUKTUR"):
        return "STRUKTURAL"
    if normalized.startswith("FUNGSI"):
        return "FUNGSIONAL"

    return "PELAKSANA"


def should_include_recipient(
    recipient: MasterTppRecipient,
    *,
    excluded_nips: set[str],
    tanggal_aktif_asn: date | None,
) -> bool:
    """Saring penerima: ASN dikecualikan & belum memenuhi Tanggal Aktif ASN."""
    if recipient.nip in excluded_nips:
        return False

    return not (
        tanggal_aktif_asn is not None
        and recipient.tmt_spmt is not None
        and recipient.tmt_spmt > tanggal_aktif_asn
    )


def build_prior_periods(periode: str) -> list[str]:
    """Daftar periode reguler Januari s.d. sebelum periode berjalan."""
    try:
        year, month = (int(part) for part in periode.split("-"))
    except ValueError:
        return []

    if month >= 13:
        return [f"{year}-{month_reguler:02d}" for month_reguler in range(1, 13)]

    return [f"{year}-{month_reguler:02d}" for month_reguler in range(1, month)]


def is_final_tax_period(periode: str, *, flagged: bool) -> bool:
    """True bila baris NIP memakai Rekonsiliasi Akhir Periode (Pasal 17)."""
    try:
        month = int(periode.split("-")[1])
    except (IndexError, ValueError):
        return flagged

    return flagged or month == 12


def months_worked(tmt_spmt: date | None, periode: str) -> int | None:
    """Masa kerja penuh (bulan) untuk PPPK pada periode 13/14."""
    if tmt_spmt is None:
        return None

    try:
        year, month = (int(part) for part in periode.split("-"))
    except ValueError:
        return None

    reference_month = 2 if month == 13 else 5 if month == 14 else month
    months = (year - tmt_spmt.year) * 12 + (reference_month - tmt_spmt.month)

    return max(0, min(12, months))


def _normalize_label(value: str | None) -> str:
    """Normalisasi label jabatan untuk pencocokan (spasi & kapitalisasi)."""
    return " ".join(str(value or "").split()).upper()


def resolve_besaran_components(
    rows: Sequence[MasterTppBesaran],
    recipient: MasterTppRecipient,
) -> tuple[TppComponents, TppComponents] | None:
    """Pilih baris besaran TPP yang cocok untuk seorang penerima.

    Urutan pencocokan (paling presisi lebih dulu):
    1. `kode_jabatan`/`jabatan_id` dari `raw_payload` penerima.
    2. `nama_jabatan` penerima (kunci cadangan untuk pejabat struktural
       yang unit penerimanya tercatat pada level OPD).
    3. `unit_id` penerima (perilaku lama: besaran didefinisikan per unit).
    4. Khusus STRUKTURAL: `jabatan_id` baris == `unit_id` penerima
       (kode jabatan struktural sama dengan kode unit posisi).
    """
    unit = (recipient.unit_id or "").strip().upper()
    jenis = normalize_jenis_jabatan(recipient.jenis_jabatan)
    jenis_rows = [row for row in rows if row.jenis_jabatan == jenis]

    if not jenis_rows:
        return None

    raw_payload = recipient.raw_payload if isinstance(recipient.raw_payload, dict) else {}
    kode_jabatan = str(
        raw_payload.get("kode_jabatan") or raw_payload.get("jabatan_id") or "",
    ).strip().upper()

    candidates: list[MasterTppBesaran] = []

    if kode_jabatan:
        candidates = [
            row for row in jenis_rows if row.jabatan_id.strip().upper() == kode_jabatan
        ]

    if not candidates:
        nama_jabatan = _normalize_label(recipient.nama_jabatan)

        if nama_jabatan:
            named = [
                row
                for row in jenis_rows
                if _normalize_label(row.nama_jabatan) == nama_jabatan
            ]

            if len(named) > 1 and unit:
                # Utamakan baris pada induk/unit yang sama dengan penerima.
                same_scope = [
                    row
                    for row in named
                    if row.induk_id.strip().upper() == unit
                    or row.unit_id.strip().upper() == unit
                ]

                if same_scope:
                    named = same_scope

            candidates = named

    if not candidates:
        candidates = [row for row in jenis_rows if row.unit_id.strip().upper() == unit]

    if not candidates and jenis == "STRUKTURAL" and unit:
        candidates = [row for row in jenis_rows if row.jabatan_id.strip().upper() == unit]

    if not candidates:
        return None

    row = sorted(candidates, key=lambda item: item.jabatan_id)[0]

    tariff = TppComponents(
        beban_kerja=row.beban_kerja,
        prestasi_kerja=row.prestasi_kerja,
        kondisi_kerja=row.kondisi_kerja,
        kelangkaan_profesi=row.kelangkaan_profesi,
    )
    additional = TppComponents(
        beban_kerja=row.tambahan_beban_kerja,
        prestasi_kerja=row.tambahan_prestasi_kerja,
        kondisi_kerja=row.tambahan_kondisi_kerja,
        kelangkaan_profesi=row.tambahan_kelangkaan_profesi,
    )

    return tariff, additional


def ensure_unit_access(user: User, unit_id: str) -> None:
    """RBAC kepemilikan OPD: Admin OPD hanya OPD-nya sendiri."""
    if user.role in GLOBAL_SCOPE_ROLES:
        return

    if user.role == "admin_opd" and user.unit_id == unit_id:
        return

    raise ForbiddenError("Anda tidak berhak mengelola pengajuan OPD lain.")


def _as_decimal(value: Any) -> Decimal:
    """Konversi aman ke Decimal."""
    if value is None:
        return ZERO

    return value if isinstance(value, Decimal) else Decimal(str(value))


# ======================================================================
# Query & agregat
# ======================================================================
async def get_master_or_404(db: AsyncSession, master_id: int) -> PengajuanMaster:
    """Ambil pengajuan master atau lempar 404."""
    master = await db.get(PengajuanMaster, master_id)

    if master is None:
        raise NotFoundError("Pengajuan TPP tidak ditemukan.")

    return master


def _to_master_response(
    master: PengajuanMaster,
    aggregate: Any | None = None,
) -> PengajuanMasterResponse:
    """Bangun DTO master beserta agregat nominal."""
    return PengajuanMasterResponse(
        id=master.id,
        periode=master.periode,
        unit_id=master.unit_id,
        batch_no=master.batch_no,
        jenis_pengajuan=master.jenis_pengajuan,  # type: ignore[arg-type]
        tanggal_pengajuan=master.tanggal_pengajuan,
        keterangan=master.keterangan,
        status_lock=master.status_lock,
        created_at=master.created_at,
        jumlah_detail=int(aggregate.jumlah) if aggregate else 0,
        total_bruto=_as_decimal(aggregate.bruto) if aggregate else ZERO,
        total_pph21=_as_decimal(aggregate.pph21) if aggregate else ZERO,
        total_bpjs=_as_decimal(aggregate.bpjs) if aggregate else ZERO,
        total_diterima=_as_decimal(aggregate.netto) if aggregate else ZERO,
    )


async def _aggregate_by_master(
    db: AsyncSession,
    master_ids: Sequence[int],
) -> dict[int, Any]:
    """Agregat nominal per pengajuan master."""
    if not master_ids:
        return {}

    rows = (
        await db.execute(
            select(
                PengajuanDetail.id_pengajuan,
                func.count().label("jumlah"),
                func.coalesce(func.sum(PengajuanDetail.tpp_bruto_awal), 0).label("bruto"),
                func.coalesce(func.sum(PengajuanDetail.pph21_tpp), 0).label("pph21"),
                func.coalesce(
                    func.sum(PengajuanDetail.bpjs_ppu_1pct + PengajuanDetail.bpjs_apbd_4pct),
                    0,
                ).label("bpjs"),
                func.coalesce(func.sum(PengajuanDetail.tpp_diterima), 0).label("netto"),
            )
            .where(PengajuanDetail.id_pengajuan.in_(master_ids))
            .group_by(PengajuanDetail.id_pengajuan),
        )
    ).all()

    return {row.id_pengajuan: row for row in rows}


async def list_pengajuan(
    db: AsyncSession,
    *,
    periode: str | None = None,
    unit_id: str | None = None,
    status_lock: bool | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[PengajuanMasterResponse], int]:
    """Daftar pengajuan master dengan filter & paginasi."""
    conditions = []

    if periode:
        conditions.append(PengajuanMaster.periode == periode)

    if unit_id:
        conditions.append(PengajuanMaster.unit_id == unit_id)

    if status_lock is not None:
        conditions.append(PengajuanMaster.status_lock.is_(status_lock))

    count_query = select(func.count()).select_from(PengajuanMaster)

    if conditions:
        count_query = count_query.where(*conditions)

    total = int((await db.execute(count_query)).scalar_one())

    query = (
        select(PengajuanMaster)
        .order_by(PengajuanMaster.periode.desc(), PengajuanMaster.unit_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    if conditions:
        query = query.where(*conditions)

    masters = list((await db.execute(query)).scalars().all())
    aggregates = await _aggregate_by_master(db, [master.id for master in masters])

    return [_to_master_response(master, aggregates.get(master.id)) for master in masters], total


async def get_pengajuan_detail_page(
    db: AsyncSession,
    *,
    master_id: int,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
) -> tuple[PengajuanMasterResponse, list[PengajuanDetailResponse], int]:
    """Ambil master + halaman detail (join nama/jenis ASN penerima)."""
    master = await get_master_or_404(db, master_id)
    aggregate = (await _aggregate_by_master(db, [master.id])).get(master.id)

    conditions = [PengajuanDetail.id_pengajuan == master.id]

    if search:
        conditions.append(PengajuanDetail.nip.ilike(f"%{search.strip()}%"))

    total = int(
        (
            await db.execute(
                select(func.count()).select_from(PengajuanDetail).where(*conditions),
            )
        ).scalar_one(),
    )

    details = list(
        (
            await db.execute(
                select(PengajuanDetail)
                .where(*conditions)
                .order_by(PengajuanDetail.nip)
                .offset((page - 1) * page_size)
                .limit(page_size),
            )
        )
        .scalars()
        .all(),
    )

    recipients: dict[str, MasterTppRecipient] = {}

    if details:
        recipient_rows = (
            await db.execute(
                select(MasterTppRecipient).where(
                    MasterTppRecipient.periode == master.periode,
                    MasterTppRecipient.unit_id == master.unit_id,
                    MasterTppRecipient.nip.in_([detail.nip for detail in details]),
                ),
            )
        ).scalars()
        recipients = {row.nip: row for row in recipient_rows}

    items = [
        PengajuanDetailResponse.model_validate(detail).model_copy(
            update={
                "nama": recipients.get(detail.nip).nama if detail.nip in recipients else None,
                "jenis_asn": (
                    recipients.get(detail.nip).jenis_asn if detail.nip in recipients else None
                ),
            },
        )
        for detail in details
    ]

    return _to_master_response(master, aggregate), items, total


# ======================================================================
# Generate
# ======================================================================
async def generate_pengajuan(
    db: AsyncSession,
    *,
    payload: GenerateRequest,
    actor: User,
) -> GenerateResponse:
    """Generate `pengajuan_master` + `pengajuan_detail` dari data penerima."""
    await ensure_period_within_max(db, payload.periode)

    year = int(payload.periode.split("-")[0])
    await ensure_ptkp_locked(db, year)

    unit = await db.get(MasterOpd, payload.unit_id)

    if unit is None:
        raise NotFoundError(f"Unit OPD '{payload.unit_id}' tidak ditemukan pada master OPD.")

    ensure_unit_access(actor, payload.unit_id)

    parameters = (
        await db.execute(
            select(CalculationParameter).where(CalculationParameter.periode == payload.periode),
        )
    ).scalar_one_or_none()

    if parameters is None:
        raise BadRequestError(
            f"Parameter perhitungan periode {payload.periode} belum tersedia. "
            "Lengkapi Setting → Parameter Perhitungan terlebih dahulu.",
        )

    existing_batches = list(
        (
            await db.execute(
                select(PengajuanMaster.batch_no).where(
                    PengajuanMaster.periode == payload.periode,
                    PengajuanMaster.unit_id == payload.unit_id,
                ),
            )
        )
        .scalars()
        .all(),
    )

    batch_no = payload.batch_no or (max(existing_batches, default=0) + 1)

    if batch_no in existing_batches:
        raise ConflictError(
            f"Batch #{batch_no} untuk {payload.unit_id} periode {payload.periode} sudah ada.",
        )

    recipients = list(
        (
            await db.execute(
                select(MasterTppRecipient).where(
                    MasterTppRecipient.periode == payload.periode,
                    MasterTppRecipient.unit_id == payload.unit_id,
                ),
            )
        )
        .scalars()
        .all(),
    )

    if not recipients:
        raise BadRequestError(
            f"Belum ada data penerima TPP untuk {payload.unit_id} periode {payload.periode}. "
            "Jalankan sinkronisasi API Penerima TPP terlebih dahulu.",
        )

    excluded_nips = set(
        (
            await db.execute(
                select(MasterPeriodFlag.nip).where(
                    MasterPeriodFlag.periode == payload.periode,
                    MasterPeriodFlag.flag_type == FLAG_ASN_DIKECUALIKAN,
                ),
            )
        )
        .scalars()
        .all(),
    )

    included = [
        recipient
        for recipient in recipients
        if should_include_recipient(
            recipient,
            excluded_nips=excluded_nips,
            tanggal_aktif_asn=parameters.tanggal_aktif_asn,
        )
    ]

    master = PengajuanMaster(
        periode=payload.periode,
        unit_id=payload.unit_id,
        batch_no=batch_no,
        jenis_pengajuan=payload.jenis_pengajuan,
        keterangan=payload.keterangan,
        status_lock=False,
        created_by=actor.id,
    )
    db.add(master)
    await db.flush()

    for recipient in included:
        db.add(
            PengajuanDetail(
                id_pengajuan=master.id,
                nip=recipient.nip,
                created_by=actor.id,
            ),
        )

    await db.flush()
    await db.commit()
    await db.refresh(master)

    logger.info(
        "Generate pengajuan %s/%s batch #%s: %s detail (%s dikecualikan)",
        payload.periode,
        payload.unit_id,
        batch_no,
        len(included),
        len(recipients) - len(included),
    )

    return GenerateResponse(
        id=master.id,
        periode=master.periode,
        unit_id=master.unit_id,
        batch_no=master.batch_no,
        jenis_pengajuan=master.jenis_pengajuan,  # type: ignore[arg-type]
        jumlah_detail=len(included),
        jumlah_dikecualikan=len(recipients) - len(included),
        message=f"Pengajuan berhasil dibuat ({len(included)} pegawai).",
    )


# ======================================================================
# Lock / Unlock
# ======================================================================
async def toggle_lock(
    db: AsyncSession,
    *,
    master_id: int,
    status_lock: bool,
    reason: str | None,
    actor: User,
) -> PengajuanMaster:
    """Kunci/buka kunci pengajuan (buka kunci khusus Super Admin/Admin Utama)."""
    master = await get_master_or_404(db, master_id)
    ensure_unit_access(actor, master.unit_id)

    if master.status_lock == status_lock:
        raise ConflictError(
            f"Pengajuan sudah dalam status {'terkunci' if status_lock else 'terbuka'}.",
        )

    if not status_lock and actor.role not in {"super_admin", "admin_utama"}:
        raise ForbiddenError("Hanya Super Admin/Admin Utama yang boleh membuka kunci pengajuan.")

    master.status_lock = status_lock
    await db.flush()

    if status_lock:
        try:
            config = await get_telegram_config(db)
            await send_alert(
                bot_token=config.get("bot_token"),
                chat_id=config.get("chat_id"),
                enabled=bool(config.get("enabled", False)),
                event="PENGAJUAN_DIKUNCI",
                detail=(
                    f"Periode <b>{master.periode}</b> — OPD <b>{master.unit_id}</b> "
                    f"batch #{master.batch_no} telah dikunci."
                ),
                actor=actor.email,
            )
        except Exception:  # noqa: BLE001 - notifikasi tidak boleh menggagalkan transaksi
            logger.exception("Gagal mengirim notifikasi Telegram kunci pengajuan.")

    logger.warning(
        "Pengajuan id=%s %s oleh %s (%s)",
        master.id,
        "DIKUNCI" if status_lock else "DIBUKA",
        actor.email,
        reason or "-",
    )

    await db.commit()
    await db.refresh(master)

    return master


# ======================================================================
# Input detail
# ======================================================================
def _apply_detail_input(detail: PengajuanDetail, item: DetailInputItem) -> None:
    """Terapkan input OPD ke satu baris detail (tanpa commit)."""
    detail.tl1 = item.tl1
    detail.tl2 = item.tl2
    detail.tl3 = item.tl3
    detail.tl4 = item.tl4
    detail.psw1 = item.psw1
    detail.psw2 = item.psw2
    detail.psw3 = item.psw3
    detail.psw4 = item.psw4
    detail.tmk = item.tmk

    detail.hari_kerja = item.hari_kerja
    detail.hari_hadir = item.hari_hadir

    if item.persentase_kehadiran is not None:
        detail.persentase_kehadiran = item.persentase_kehadiran
    elif item.hari_kerja > 0:
        detail.persentase_kehadiran = (
            Decimal(item.hari_hadir) / Decimal(item.hari_kerja) * Decimal("100")
        ).quantize(Decimal("0.01"))
    else:
        detail.persentase_kehadiran = None

    detail.jasa_pelayanan = item.jasa_pelayanan
    detail.zakat = item.zakat


async def update_details(
    db: AsyncSession,
    *,
    master_id: int,
    items: list[DetailInputItem],
    actor: User,
) -> int:
    """Simpan input detail OPD (ditolak bila pengajuan terkunci)."""
    master = await get_master_or_404(db, master_id)
    ensure_unit_access(actor, master.unit_id)

    if master.status_lock:
        raise ConflictError("Pengajuan terkunci — data tidak dapat diubah.")

    detail_ids = [item.id for item in items]

    if len(set(detail_ids)) != len(detail_ids):
        raise BadRequestError("Payload berisi ID detail duplikat.")

    details = {
        detail.id: detail
        for detail in (
            await db.execute(
                select(PengajuanDetail).where(
                    PengajuanDetail.id.in_(detail_ids),
                    PengajuanDetail.id_pengajuan == master.id,
                ),
            )
        )
        .scalars()
        .all()
    }

    missing = [detail_id for detail_id in detail_ids if detail_id not in details]

    if missing:
        raise NotFoundError(f"Detail pengajuan tidak ditemukan: {missing}")

    for item in items:
        _apply_detail_input(details[item.id], item)

    await db.flush()
    await db.commit()

    logger.info(
        "Input detail pengajuan id=%s: %s baris disimpan oleh %s",
        master.id,
        len(items),
        actor.email,
    )

    return len(items)


# ======================================================================
# Proses Hitung
# ======================================================================
async def _load_maps(
    db: AsyncSession,
    *,
    master: PengajuanMaster,
    nips: list[str],
) -> dict[str, Any]:
    """Muat seluruh data pendukung kalkulasi secara bulk (hindari N+1)."""
    salary_rows = (
        await db.execute(
            select(MasterSalary).where(
                MasterSalary.periode == master.periode,
                MasterSalary.nip.in_(nips),
            ),
        )
    ).scalars()
    performance_rows = (
        await db.execute(
            select(MasterPerformanceScore).where(
                MasterPerformanceScore.periode == master.periode,
                MasterPerformanceScore.nip.in_(nips),
            ),
        )
    ).scalars()
    leave_rows = (
        await db.execute(
            select(MasterLeave).where(
                MasterLeave.periode == master.periode,
                MasterLeave.nip.in_(nips),
            ),
        )
    ).scalars()
    hukdis_rows = (
        await db.execute(
            select(MasterDisciplinaryAction).where(
                MasterDisciplinaryAction.periode == master.periode,
                MasterDisciplinaryAction.nip.in_(nips),
            ),
        )
    ).scalars()
    nrb_rows = (
        await db.execute(
            select(MasterNrb).where(
                MasterNrb.periode == master.periode,
                MasterNrb.nip.in_(nips),
            ),
        )
    ).scalars()
    flag_rows = (
        await db.execute(
            select(MasterPeriodFlag).where(
                MasterPeriodFlag.periode == master.periode,
                MasterPeriodFlag.nip.in_(nips),
            ),
        )
    ).scalars()
    ptkp_rows = (
        await db.execute(
            select(MasterPtkpAnnual).where(
                MasterPtkpAnnual.tahun == int(master.periode.split("-")[0]),
                MasterPtkpAnnual.nip.in_(nips),
            ),
        )
    ).scalars()
    recipient_rows = (
        await db.execute(
            select(MasterTppRecipient).where(
                MasterTppRecipient.periode == master.periode,
                MasterTppRecipient.nip.in_(nips),
            ),
        )
    ).scalars()

    flags_by_nip: dict[str, set[str]] = {}

    for flag in flag_rows:
        flags_by_nip.setdefault(flag.nip, set()).add(flag.flag_type)

    return {
        "salary": {row.nip: row for row in salary_rows},
        "performance": {row.nip: row.nilai_kinerja for row in performance_rows},
        "leave": {row.nip: row.jenis_cuti for row in leave_rows},
        "hukdis": {row.nip: row.tingkat_hukuman for row in hukdis_rows},
        "nrb": {row.nip: row.nilai_nrb for row in nrb_rows},
        "flags": flags_by_nip,
        "ptkp": {row.nip: row for row in ptkp_rows},
        "recipients": {row.nip: row for row in recipient_rows},
    }


async def _load_annual_reconciliation(
    db: AsyncSession,
    *,
    master: PengajuanMaster,
    nips: list[str],
) -> dict[str, AnnualReconciliation]:
    """Agregat tahun berjalan (Jan s.d. periode sebelumnya) per NIP."""
    prior_periods = build_prior_periods(master.periode)

    if not prior_periods:
        return {}

    salary_rows = (
        await db.execute(
            select(
                MasterSalary.nip,
                func.coalesce(func.sum(MasterSalary.gaji_bruto), 0).label("bruto"),
                func.coalesce(
                    func.sum(MasterSalary.biaya_jabatan + MasterSalary.iuran_pensiun),
                    0,
                ).label("pengurang"),
                func.coalesce(func.sum(MasterSalary.pph21_gaji), 0).label("pph21"),
            )
            .where(
                MasterSalary.periode.in_(prior_periods),
                MasterSalary.nip.in_(nips),
            )
            .group_by(MasterSalary.nip),
        )
    ).all()

    detail_rows = (
        await db.execute(
            select(
                PengajuanDetail.nip,
                func.coalesce(func.sum(PengajuanDetail.tpp_diperhitungkan), 0).label("tpp"),
                func.coalesce(func.sum(PengajuanDetail.zakat), 0).label("zakat"),
                func.coalesce(func.sum(PengajuanDetail.pph21_tpp), 0).label("ter_tpp"),
            )
            .join(PengajuanMaster, PengajuanDetail.id_pengajuan == PengajuanMaster.id)
            .where(
                PengajuanMaster.unit_id == master.unit_id,
                PengajuanMaster.periode.in_(prior_periods),
                PengajuanDetail.nip.in_(nips),
            )
            .group_by(PengajuanDetail.nip),
        )
    ).all()

    salary_map = {row.nip: row for row in salary_rows}
    detail_map = {row.nip: row for row in detail_rows}
    result: dict[str, AnnualReconciliation] = {}

    for nip in nips:
        salary = salary_map.get(nip)
        detail = detail_map.get(nip)

        result[nip] = AnnualReconciliation(
            bruto_setahun=_as_decimal(salary.bruto if salary else 0)
            + _as_decimal(detail.tpp if detail else 0),
            pengurang_setahun=_as_decimal(salary.pengurang if salary else 0)
            + _as_decimal(detail.zakat if detail else 0),
            pph21_gaji_setahun=_as_decimal(salary.pph21 if salary else 0),
            total_ter_tpp_sebelumnya=_as_decimal(detail.ter_tpp if detail else 0),
        )

    return result


async def _unclosed_prior_periods(db: AsyncSession, master: PengajuanMaster) -> list[str]:
    """Periode reguler sebelumnya yang belum berstatus terkunci."""
    prior_periods = build_prior_periods(master.periode)

    if not prior_periods:
        return []

    locked_periods = set(
        (
            await db.execute(
                select(PengajuanMaster.periode).where(
                    PengajuanMaster.unit_id == master.unit_id,
                    PengajuanMaster.periode.in_(prior_periods),
                    PengajuanMaster.status_lock.is_(True),
                ),
            )
        )
        .scalars()
        .all(),
    )

    return [periode for periode in prior_periods if periode not in locked_periods]


async def calculate_pengajuan(
    db: AsyncSession,
    *,
    master_id: int,
    actor: User,
    force_unclosed_prior_periods: bool = False,
) -> CalculateResponse:
    """Jalankan Calculation Engine untuk seluruh baris detail pengajuan."""
    master = await get_master_or_404(db, master_id)
    ensure_unit_access(actor, master.unit_id)

    if master.status_lock:
        raise ConflictError("Pengajuan terkunci — Proses Hitung tidak dapat dijalankan.")

    year = int(master.periode.split("-")[0])
    await ensure_ptkp_locked(db, year)

    parameters_model = (
        await db.execute(
            select(CalculationParameter).where(CalculationParameter.periode == master.periode),
        )
    ).scalar_one_or_none()

    if parameters_model is None:
        raise BadRequestError(
            f"Parameter perhitungan periode {master.periode} belum tersedia.",
        )

    ter_rows = list(
        (
            await db.execute(
                select(MasterTerBracket)
                .where(MasterTerBracket.tahun == year)
                .order_by(MasterTerBracket.kategori, MasterTerBracket.bruto_min),
            )
        )
        .scalars()
        .all(),
    )
    pph17_rows = list(
        (
            await db.execute(
                select(MasterPph17Bracket)
                .where(MasterPph17Bracket.tahun == year)
                .order_by(MasterPph17Bracket.pkp_min),
            )
        )
        .scalars()
        .all(),
    )

    if not ter_rows:
        raise BadRequestError(
            f"Dataset TER tahun {year} belum di-seed. Jalankan seeder regulasi terlebih dahulu.",
        )

    details = list(
        (
            await db.execute(
                select(PengajuanDetail)
                .where(PengajuanDetail.id_pengajuan == master.id)
                .order_by(PengajuanDetail.nip),
            )
        )
        .scalars()
        .all(),
    )

    if not details:
        raise BadRequestError("Pengajuan belum memiliki baris detail.")

    nips = [detail.nip for detail in details]
    maps = await _load_maps(db, master=master, nips=nips)
    annual_map = await _load_annual_reconciliation(db, master=master, nips=nips)

    besaran_rows = list(
        (
            await db.execute(
                select(MasterTppBesaran).where(MasterTppBesaran.periode == master.periode),
            )
        )
        .scalars()
        .all(),
    )

    # --- Validasi lock periode sebelumnya (khusus baris Akhir Periode Pajak) ---
    prior_period_warnings: list[str] = []
    unclosed = await _unclosed_prior_periods(db, master)
    has_final_period_rows = any(
        is_final_tax_period(
            master.periode,
            flagged=FLAG_AKHIR_PERIODE in maps["flags"].get(detail.nip, set()),
        )
        for detail in details
    )

    if unclosed and has_final_period_rows:
        periode_text = ", ".join(unclosed)

        if actor.role == "admin_opd":
            raise ForbiddenError(
                "Proses Hitung Akhir Periode diblokir: periode berikut belum terkunci → "
                f"{periode_text}. Hubungi Admin Utama/Super Admin.",
            )

        if not force_unclosed_prior_periods:
            raise ConflictError(
                "Periode sebelumnya belum terkunci: "
                f"{periode_text}. Kirim ulang dengan `force_unclosed_prior_periods: true` "
                "untuk melanjutkan (akan tercatat pada audit trail).",
            )

        prior_period_warnings.append(f"Force hitung tanpa lock periode: {periode_text}")

    engine_parameters = PeriodParameters.from_model(parameters_model)
    ter_brackets = build_ter_brackets(
        [
            {
                "bruto_min": str(row.bruto_min),
                "bruto_max": None if row.bruto_max is None else str(row.bruto_max),
                "tarif_persen": str(row.tarif_persen),
            }
            for row in ter_rows
        ],
    )
    pph17_brackets = build_pph17_brackets(
        [
            {
                "pkp_min": str(row.pkp_min),
                "pkp_max": None if row.pkp_max is None else str(row.pkp_max),
                "tarif_persen": str(row.tarif_persen),
            }
            for row in pph17_rows
        ],
    )

    now = datetime.now(UTC)
    total_bruto = ZERO
    total_pph21 = ZERO
    total_bpjs_ppu = ZERO
    total_bpjs_apbd = ZERO
    total_diterima = ZERO

    for detail in details:
        recipient = maps["recipients"].get(detail.nip)
        salary_model = maps["salary"].get(detail.nip)
        ptkp_model = maps["ptkp"].get(detail.nip)
        flags = maps["flags"].get(detail.nip, set())
        resolved = (
            resolve_besaran_components(besaran_rows, recipient) if recipient is not None else None
        )
        tariff, additional = (
            resolved if resolved is not None else (TppComponents(), TppComponents())
        )

        employee = EmployeeContext(
            nip=detail.nip,
            nama=recipient.nama if recipient else "",
            jenis_asn=(recipient.jenis_asn if recipient else "PNS").upper(),
            golongan=recipient.golongan if recipient else None,
            unit_id=master.unit_id,
            nilai_kinerja=maps["performance"].get(detail.nip),
            excluded_from_performance=FLAG_ASN_DIKECUALIKAN in flags,
            not_assessing_subordinate=FLAG_TIDAK_MENILAI in flags,
            nilai_nrb=maps["nrb"].get(detail.nip),
            tl1=detail.tl1,
            tl2=detail.tl2,
            tl3=detail.tl3,
            tl4=detail.tl4,
            psw1=detail.psw1,
            psw2=detail.psw2,
            psw3=detail.psw3,
            psw4=detail.psw4,
            tmk=detail.tmk,
            hari_kerja=detail.hari_kerja,
            hari_hadir=detail.hari_hadir,
            persentase_kehadiran=detail.persentase_kehadiran,
            jenis_cuti=maps["leave"].get(detail.nip),
            tingkat_hukuman=maps["hukdis"].get(detail.nip),
            jasa_pelayanan=detail.jasa_pelayanan,
            zakat=detail.zakat,
            is_fungsional_80=FLAG_FUNGSIONAL_80 in flags,
            is_cpns_pppk_80=FLAG_CPNS_PPPK_80 in flags,
            masa_kerja_bulan=(
                months_worked(recipient.tmt_spmt, master.periode) if recipient else None
            ),
        )

        result = calculate(
            CalculationInput(
                periode=master.periode,
                employee=employee,
                salary=SalaryComponents.from_model(salary_model),
                parameters=engine_parameters,
                tariff=tariff,
                additional=additional,
                ptkp=PtkpProfile(
                    status_kawin=ptkp_model.status_kawin if ptkp_model else "TK",
                    jumlah_tanggungan=ptkp_model.jumlah_tanggungan if ptkp_model else 0,
                ),
                ter_brackets=ter_brackets,
                pph17_brackets=pph17_brackets,
                annual=annual_map.get(detail.nip),
                is_final_period=is_final_tax_period(
                    master.periode,
                    flagged=FLAG_AKHIR_PERIODE in flags,
                ),
            ),
        )

        detail.tpp_bruto_awal = result.tpp_bruto_awal
        detail.prk_persen = result.prk_persen
        detail.dk_persen = result.dk_persen
        detail.tpp_diperhitungkan = result.total_tpp_diperhitungkan
        detail.pph21_tpp = result.pph21_tpp
        detail.pph21_final_jaspel = result.pph21_final_jaspel
        detail.pph21_kelebihan_bayar = result.pph21_kelebihan_bayar
        detail.bpjs_ppu_1pct = result.bpjs_ppu_1pct
        detail.bpjs_apbd_4pct = result.bpjs_apbd_4pct
        detail.tpp_diterima = result.tpp_diterima
        detail.calc_snapshot = result.snapshot
        detail.calculated_at = now

        total_bruto += result.tpp_bruto_awal
        total_pph21 += result.pph21_tpp
        total_bpjs_ppu += result.bpjs_ppu_1pct
        total_bpjs_apbd += result.bpjs_apbd_4pct
        total_diterima += result.tpp_diterima

    await db.flush()
    await db.commit()

    logger.info(
        "Proses Hitung pengajuan id=%s: %s baris oleh %s",
        master.id,
        len(details),
        actor.email,
    )

    return CalculateResponse(
        id=master.id,
        processed=len(details),
        total_bruto=total_bruto,
        total_pph21=total_pph21,
        total_bpjs_ppu=total_bpjs_ppu,
        total_bpjs_apbd=total_bpjs_apbd,
        total_diterima=total_diterima,
        calculated_at=now,
        prior_period_warnings=prior_period_warnings,
    )
