"""Service Dashboard Summary & Monitoring.

Seluruh agregasi memakai `Decimal` (fungsi `_dec`) dan membaca data
`pengajuan_detail` yang sudah dihitung. Admin OPD otomatis dibatasi
pada `unit_id` miliknya.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import ensure_period_within_max
from app.models.pencairan import PencairanApproval
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.system import CalculationParameter, MasterOpd
from app.models.user import User
from app.schemas.dashboard import (
    DashboardContext,
    DashboardKpi,
    DashboardStats,
    DashboardSummaryResponse,
    MonitoringBpjsRow,
    MonitoringPph21Row,
    MonitoringTppRow,
    OpdProgressRow,
)
from app.services.ptkp_service import get_lock
from app.services.settings_service import get_max_period, is_maintenance_mode
from app.services.tax_engine import quantize_money

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
STATUS_APPROVED = "APPROVED"


def _dec(value: Any) -> Decimal:
    """Konversi aman ke Decimal 2 desimal."""
    if value is None:
        return ZERO

    return quantize_money(value if isinstance(value, Decimal) else Decimal(str(value)))


def scope_unit_for_actor(actor: User, unit_id: str | None) -> str | None:
    """Admin OPD selalu dibatasi pada unit miliknya."""
    if actor.role == "admin_opd":
        return actor.unit_id

    return unit_id


def compute_percentage(part: int | Decimal, total: int | Decimal) -> Decimal:
    """Persentase 2 desimal (0 bila total 0)."""
    total_dec = Decimal(str(total))
    part_dec = Decimal(str(part))

    if total_dec <= ZERO:
        return ZERO

    return quantize_money(part_dec / total_dec * Decimal("100"))


async def _unit_names(db: AsyncSession) -> dict[str, str]:
    """Peta `unit_id` â†’ nama unit OPD."""
    rows = (await db.execute(select(MasterOpd.unit_id, MasterOpd.nama_unit))).all()

    return {row.unit_id: row.nama_unit for row in rows}


async def _aggregate_details(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
) -> dict[str, dict[str, Any]]:
    """Agregasi nominal detail pengajuan per OPD."""
    query = (
        select(
            PengajuanMaster.unit_id.label("unit_id"),
            func.count(PengajuanDetail.id).label("jumlah_asn"),
            func.coalesce(func.sum(PengajuanDetail.tpp_bruto_awal), 0).label("bruto"),
            func.coalesce(func.sum(PengajuanDetail.tpp_diperhitungkan), 0).label(
                "diperhitungkan",
            ),
            func.coalesce(func.sum(PengajuanDetail.pph21_tpp), 0).label("pph21_tpp"),
            func.coalesce(func.sum(PengajuanDetail.pph21_final_jaspel), 0).label("pph_final"),
            func.coalesce(func.sum(PengajuanDetail.pph21_kelebihan_bayar), 0).label(
                "kelebihan",
            ),
            func.coalesce(func.sum(PengajuanDetail.bpjs_ppu_1pct), 0).label("bpjs_ppu"),
            func.coalesce(func.sum(PengajuanDetail.bpjs_apbd_4pct), 0).label("bpjs_apbd"),
            func.coalesce(func.sum(PengajuanDetail.tpp_diterima), 0).label("diterima"),
        )
        .join(PengajuanMaster, PengajuanDetail.id_pengajuan == PengajuanMaster.id)
        .where(PengajuanMaster.periode == periode)
        .group_by(PengajuanMaster.unit_id)
    )

    if unit_id:
        query = query.where(PengajuanMaster.unit_id == unit_id)

    rows = (await db.execute(query)).all()

    return {
        row.unit_id: {
            "jumlah_asn": int(row.jumlah_asn),
            "bruto": _dec(row.bruto),
            "diperhitungkan": _dec(row.diperhitungkan),
            "pph21_tpp": _dec(row.pph21_tpp),
            "pph_final": _dec(row.pph_final),
            "kelebihan": _dec(row.kelebihan),
            "bpjs_ppu": _dec(row.bpjs_ppu),
            "bpjs_apbd": _dec(row.bpjs_apbd),
            "diterima": _dec(row.diterima),
        }
        for row in rows
    }


async def _aggregate_pengajuan(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
) -> dict[str, dict[str, int]]:
    """Jumlah pengajuan & status lock per OPD."""
    query = (
        select(
            PengajuanMaster.unit_id.label("unit_id"),
            func.count().label("jumlah"),
            func.coalesce(
                func.sum(case((PengajuanMaster.status_lock.is_(True), 1), else_=0)),
                0,
            ).label("locked"),
        )
        .where(PengajuanMaster.periode == periode)
        .group_by(PengajuanMaster.unit_id)
    )

    if unit_id:
        query = query.where(PengajuanMaster.unit_id == unit_id)

    rows = (await db.execute(query)).all()

    return {
        row.unit_id: {"jumlah": int(row.jumlah), "locked": int(row.locked)} for row in rows
    }


async def _aggregate_approvals(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
) -> dict[str, dict[str, int]]:
    """Jumlah penetapan pencairan APPROVED & ASN dicairkan per OPD."""
    query = (
        select(
            PencairanApproval.unit_id.label("unit_id"),
            func.count().label("jumlah"),
            func.coalesce(func.sum(PencairanApproval.total_pegawai), 0).label("asn"),
        )
        .where(
            PencairanApproval.periode == periode,
            PencairanApproval.status == STATUS_APPROVED,
        )
        .group_by(PencairanApproval.unit_id)
    )

    if unit_id:
        query = query.where(PencairanApproval.unit_id == unit_id)

    rows = (await db.execute(query)).all()

    return {
        row.unit_id: {"jumlah": int(row.jumlah), "asn": int(row.asn)} for row in rows
    }


# ======================================================================
# Dashboard Summary
# ======================================================================
async def dashboard_summary(
    db: AsyncSession,
    *,
    periode: str,
    actor: User,
) -> DashboardSummaryResponse:
    """Ringkasan dashboard (Executive Context + KPI + progres OPD)."""
    await ensure_period_within_max(db, periode)

    year = int(periode.split("-")[0])
    scope_unit = scope_unit_for_actor(actor, None)

    details = await _aggregate_details(db, periode=periode, unit_id=scope_unit)
    pengajuan = await _aggregate_pengajuan(db, periode=periode, unit_id=scope_unit)
    approvals = await _aggregate_approvals(db, periode=periode, unit_id=scope_unit)
    names = await _unit_names(db)

    unit_ids = sorted(set(details) | set(pengajuan) | set(approvals))
    per_opd: list[OpdProgressRow] = []

    for unit_id in unit_ids:
        detail = details.get(unit_id, {})
        pengajuan_row = pengajuan.get(unit_id, {})
        approval_row = approvals.get(unit_id, {})
        jumlah_asn = int(detail.get("jumlah_asn", 0))
        jumlah_cair = int(approval_row.get("asn", 0))

        per_opd.append(
            OpdProgressRow(
                unit_id=unit_id,
                nama_unit=names.get(unit_id),
                jumlah_pengajuan=int(pengajuan_row.get("jumlah", 0)),
                jumlah_locked=int(pengajuan_row.get("locked", 0)),
                jumlah_asn=jumlah_asn,
                tpp_bruto=_dec(detail.get("bruto")),
                tpp_diterima=_dec(detail.get("diterima")),
                jumlah_cair=jumlah_cair,
                persen_cair=compute_percentage(jumlah_cair, jumlah_asn),
            ),
        )

    # --- KPI pengguna & periode ---
    role_rows = (await db.execute(select(User.role, func.count()).group_by(User.role))).all()
    users_by_role = {str(role): int(count) for role, count in role_rows}
    total_users = sum(users_by_role.values())
    active_users = int(
        (
            await db.execute(
                select(func.count()).select_from(User).where(User.is_active.is_(True)),
            )
        ).scalar_one(),
    )
    periods_row = (
        await db.execute(
            select(
                func.count(func.distinct(CalculationParameter.periode)),
                func.min(CalculationParameter.periode),
                func.max(CalculationParameter.periode),
            ),
        )
    ).one()

    # --- Total realisasi ---
    stats = DashboardStats(
        total_tpp_bruto=sum((row.tpp_bruto for row in per_opd), ZERO),
        total_tpp_diperhitungkan=sum(
            (_dec(item.get("diperhitungkan")) for item in details.values()),
            ZERO,
        ),
        total_tpp_netto=sum((row.tpp_diterima for row in per_opd), ZERO),
        total_pph21=sum(
            (
                _dec(item.get("pph21_tpp")) + _dec(item.get("pph_final"))
                for item in details.values()
            ),
            ZERO,
        ),
        total_bpjs_ppu=sum((_dec(item.get("bpjs_ppu")) for item in details.values()), ZERO),
        total_bpjs_apbd=sum((_dec(item.get("bpjs_apbd")) for item in details.values()), ZERO),
        jumlah_pengajuan=sum(row.jumlah_pengajuan for row in per_opd),
        jumlah_pengajuan_locked=sum(row.jumlah_locked for row in per_opd),
        jumlah_pencairan_approved=sum(item.get("jumlah", 0) for item in approvals.values()),
        jumlah_asn_dicairkan=sum(row.jumlah_cair for row in per_opd),
    )

    max_period = await get_max_period(db)
    maintenance_mode = await is_maintenance_mode(db)
    ptkp_lock = await get_lock(db, year)

    return DashboardSummaryResponse(
        context=DashboardContext(
            user_email=actor.email,
            user_name=actor.full_name,
            role=actor.role,
            unit_id=actor.unit_id,
            periode=periode,
            max_period=max_period,
            maintenance_mode=maintenance_mode,
            ptkp_tahun=year,
            ptkp_locked=bool(ptkp_lock and ptkp_lock.is_locked),
        ),
        kpi=DashboardKpi(
            total_users=total_users,
            active_users=active_users,
            users_by_role=users_by_role,
            total_periods=int(periods_row[0] or 0),
            first_period=periods_row[1],
            last_period=periods_row[2],
        ),
        stats=stats,
        per_opd=per_opd,
        generated_at=datetime.now(UTC),
    )


# ======================================================================
# Monitoring
# ======================================================================
async def _monitoring_rows(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
    actor: User,
) -> list[tuple[str, str | None, dict[str, Any]]]:
    await ensure_period_within_max(db, periode)

    scoped_unit = scope_unit_for_actor(actor, unit_id)
    details = await _aggregate_details(db, periode=periode, unit_id=scoped_unit)
    names = await _unit_names(db)

    return [
        (unit, names.get(unit), data)
        for unit, data in sorted(details.items())
    ]


async def monitoring_tpp(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
    actor: User,
) -> list[MonitoringTppRow]:
    """Monitoring TPP per OPD."""
    rows = await _monitoring_rows(db, periode=periode, unit_id=unit_id, actor=actor)

    return [
        MonitoringTppRow(
            unit_id=unit,
            nama_unit=nama,
            jumlah_asn=int(data["jumlah_asn"]),
            tpp_bruto=_dec(data["bruto"]),
            tpp_diperhitungkan=_dec(data["diperhitungkan"]),
            tpp_diterima=_dec(data["diterima"]),
        )
        for unit, nama, data in rows
    ]


async def monitoring_pph21(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
    actor: User,
) -> list[MonitoringPph21Row]:
    """Monitoring PPh 21 per OPD."""
    rows = await _monitoring_rows(db, periode=periode, unit_id=unit_id, actor=actor)

    result: list[MonitoringPph21Row] = []

    for unit, nama, data in rows:
        pph_tpp = _dec(data["pph21_tpp"])
        pph_final = _dec(data["pph_final"])

        result.append(
            MonitoringPph21Row(
                unit_id=unit,
                nama_unit=nama,
                jumlah_asn=int(data["jumlah_asn"]),
                pph21_tpp=pph_tpp,
                pph21_final_jaspel=pph_final,
                pph21_kelebihan_bayar=_dec(data["kelebihan"]),
                total_pph21=quantize_money(pph_tpp + pph_final),
            ),
        )

    return result


async def monitoring_bpjs(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
    actor: User,
) -> list[MonitoringBpjsRow]:
    """Monitoring BPJS Kesehatan per OPD."""
    rows = await _monitoring_rows(db, periode=periode, unit_id=unit_id, actor=actor)

    result: list[MonitoringBpjsRow] = []

    for unit, nama, data in rows:
        ppu = _dec(data["bpjs_ppu"])
        apbd = _dec(data["bpjs_apbd"])

        result.append(
            MonitoringBpjsRow(
                unit_id=unit,
                nama_unit=nama,
                jumlah_asn=int(data["jumlah_asn"]),
                bpjs_ppu_1pct=ppu,
                bpjs_apbd_4pct=apbd,
                total_bpjs=quantize_money(ppu + apbd),
            ),
        )

    return result
