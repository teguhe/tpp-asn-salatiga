"""Service export & cetak: menyusun data lalu memanggil renderer/Excel builder."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.master_data import MasterPerformanceScore, MasterTppRecipient
from app.models.pencairan import PencairanApproval, PencairanApprovalItem
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.ptkp import MasterSpecialFinalTpp
from app.models.system import MasterOpd
from app.models.user import User
from app.services.excel_export import (
    build_bank_workbook,
    build_bruto_workbook,
    build_disiplin_workbook,
)
from app.services.pengajuan_service import ensure_unit_access
from app.services.report_renderer import (
    build_bukti_penetapan,
    build_discipline,
    build_lampiran_b,
    build_special_final,
    render_pdf,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HTML_MEDIA_TYPE = "text/html; charset=utf-8"
PDF_MEDIA_TYPE = "application/pdf"


def safe_filename(value: str) -> str:
    """Normalisasi nama file unduhan."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")

    return cleaned or "document"


# ======================================================================
# Data assembly
# ======================================================================
async def _load_master_bundle(
    db: AsyncSession,
    *,
    master_id: int,
) -> dict[str, Any]:
    """Muat master + detail + penerima + OPD + nilai kinerja."""
    master = await db.get(PengajuanMaster, master_id)

    if master is None:
        raise NotFoundError("Pengajuan tidak ditemukan.")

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

    recipients = {
        row.nip: row
        for row in (
            await db.execute(
                select(MasterTppRecipient).where(
                    MasterTppRecipient.periode == master.periode,
                    MasterTppRecipient.unit_id == master.unit_id,
                ),
            )
        )
        .scalars()
        .all()
    }
    performance = {
        row.nip: row.nilai_kinerja
        for row in (
            await db.execute(
                select(MasterPerformanceScore).where(
                    MasterPerformanceScore.periode == master.periode,
                    MasterPerformanceScore.nip.in_([detail.nip for detail in details]),
                ),
            )
        )
        .scalars()
        .all()
    }
    opd = await db.get(MasterOpd, master.unit_id)

    return {
        "master": master,
        "details": details,
        "recipients": recipients,
        "performance": performance,
        "opd": opd,
    }


def _detail_row(
    detail: PengajuanDetail,
    recipient: MasterTppRecipient | None,
    *,
    nilai_kinerja: Any = None,
) -> dict[str, Any]:
    """Bangun dict baris laporan dari satu detail pengajuan."""
    snapshot = detail.calc_snapshot if isinstance(detail.calc_snapshot, dict) else {}
    pagu = snapshot.get("pagu_kriteria") if isinstance(snapshot.get("pagu_kriteria"), dict) else {}

    return {
        "nip": detail.nip,
        "nama": recipient.nama if recipient else detail.nip,
        "jabatan": recipient.nama_jabatan if recipient else "",
        "kelas": recipient.kelas_jabatan if recipient else "",
        "nomor_rekening": recipient.nomor_rekening if recipient else None,
        "nilai_kinerja": nilai_kinerja if nilai_kinerja is not None else "-",
        # Nominal.
        "tpp_bruto": detail.tpp_diperhitungkan,
        "tpp_diperhitungkan": detail.tpp_diperhitungkan,
        "beban_kerja": pagu.get("beban_kerja", ZERO),
        "prestasi_kerja": pagu.get("prestasi_kerja", ZERO),
        "kondisi_kerja": pagu.get("kondisi_kerja", ZERO),
        "kelangkaan_profesi": pagu.get("kelangkaan_profesi", ZERO),
        "jasa_pelayanan": detail.jasa_pelayanan,
        "pph21": detail.pph21_tpp,
        "pph_final": detail.pph21_final_jaspel,
        "kelebihan": detail.pph21_kelebihan_bayar,
        "bpjs_ppu": detail.bpjs_ppu_1pct,
        "bpjs_apbd": detail.bpjs_apbd_4pct,
        "tpp_diterima": detail.tpp_diterima,
        "prk_persen": detail.prk_persen,
        "dk_persen": detail.dk_persen,
        # Disiplin.
        "tl1": detail.tl1,
        "tl2": detail.tl2,
        "tl3": detail.tl3,
        "tl4": detail.tl4,
        "psw1": detail.psw1,
        "psw2": detail.psw2,
        "psw3": detail.psw3,
        "psw4": detail.psw4,
        "tmk": detail.tmk,
        "kehadiran": detail.persentase_kehadiran or ZERO,
        "potongan_dk": detail.potongan_kehadiran_dk_pct,
    }


def _opd_dict(opd: MasterOpd | None) -> dict[str, Any]:
    if opd is None:
        return {}

    return {
        "unit_id": opd.unit_id,
        "nama_unit": opd.nama_unit,
        "pa_nama": opd.pa_nama,
        "pa_nip": opd.pa_nip,
        "bendahara_nama": opd.bendahara_nama,
        "bendahara_nip": opd.bendahara_nip,
    }


def _master_dict(master: PengajuanMaster) -> dict[str, Any]:
    return {
        "id": master.id,
        "periode": master.periode,
        "unit_id": master.unit_id,
        "batch_no": master.batch_no,
        "jenis_pengajuan": master.jenis_pengajuan,
    }


def _finish(content: str, *, as_pdf: bool, filename: str) -> tuple[bytes | str, str, str]:
    """Konversi HTML → PDF (bila diminta) + media type."""
    if not as_pdf:
        return content, filename, HTML_MEDIA_TYPE

    return render_pdf(content), filename, PDF_MEDIA_TYPE


# ======================================================================
# Export per pengajuan
# ======================================================================
async def export_lampiran_b(
    db: AsyncSession,
    *,
    master_id: int,
    lampiran: str,
    as_pdf: bool,
    actor: User,
) -> tuple[bytes | str, str, str]:
    """Lampiran B.1–B.6 untuk satu pengajuan."""
    bundle = await _load_master_bundle(db, master_id=master_id)
    master: PengajuanMaster = bundle["master"]
    ensure_unit_access(actor, master.unit_id)

    rows = [
        _detail_row(
            detail,
            bundle["recipients"].get(detail.nip),
            nilai_kinerja=bundle["performance"].get(detail.nip),
        )
        for detail in bundle["details"]
    ]

    html = build_lampiran_b(
        lampiran=lampiran,
        master=_master_dict(master),
        items=rows,
        opd=_opd_dict(bundle["opd"]),
    )
    filename = safe_filename(
        f"Lampiran-{lampiran.upper()}-{master.unit_id}-{master.periode}",
    ) + (".pdf" if as_pdf else ".html")

    return _finish(html, as_pdf=as_pdf, filename=filename)


async def export_bank_xlsx(
    db: AsyncSession,
    *,
    master_id: int,
    actor: User,
) -> tuple[bytes, str, str]:
    """Excel pemindahbukuan bank untuk satu pengajuan."""
    bundle = await _load_master_bundle(db, master_id=master_id)
    master: PengajuanMaster = bundle["master"]
    ensure_unit_access(actor, master.unit_id)

    rows = [
        {
            "nip": detail.nip,
            "nama": bundle["recipients"].get(detail.nip).nama
            if detail.nip in bundle["recipients"]
            else detail.nip,
            "tpp_bruto": detail.tpp_diperhitungkan,
            "tpp_diterima": detail.tpp_diterima,
            "nomor_rekening": (
                bundle["recipients"].get(detail.nip).nomor_rekening
                if detail.nip in bundle["recipients"]
                else None
            ),
        }
        for detail in bundle["details"]
    ]

    content = build_bank_workbook(periode=master.periode, unit_id=master.unit_id, rows=rows)
    filename = safe_filename(f"Pemindahbukuan-Bank-{master.unit_id}-{master.periode}") + ".xlsx"

    return content, filename, XLSX_MEDIA_TYPE


# ======================================================================
# Bukti penetapan
# ======================================================================
async def export_bukti_penetapan(
    db: AsyncSession,
    *,
    approval_id: int,
    as_pdf: bool,
    actor: User,
) -> tuple[bytes | str, str, str]:
    """Bukti Penetapan Pencairan (snapshot immutable)."""
    approval = await db.get(PencairanApproval, approval_id)

    if approval is None:
        raise NotFoundError("Penetapan pencairan tidak ditemukan.")

    ensure_unit_access(actor, approval.unit_id)

    items = list(
        (
            await db.execute(
                select(PencairanApprovalItem)
                .where(PencairanApprovalItem.approval_id == approval.id)
                .order_by(PencairanApprovalItem.nip),
            )
        )
        .scalars()
        .all(),
    )
    approver = await db.get(User, approval.approved_by)
    opd = await db.get(MasterOpd, approval.unit_id)

    rows = [
        {
            "nip": item.nip,
            "nama": item.nama,
            "tpp_bruto": item.tpp_bruto,
            "pph21": item.pph21_tpp + item.pph21_final_jaspel,
            "bpjs_ppu": item.bpjs_ppu_1pct,
            "tpp_diterima": item.tpp_diterima,
        }
        for item in items
    ]

    html = build_bukti_penetapan(
        approval={
            "nomor_penetapan": approval.nomor_penetapan,
            "periode": approval.periode,
            "unit_id": approval.unit_id,
            "total_pegawai": approval.total_pegawai,
            "status": approval.status,
            "approved_by_name": approver.full_name if approver else None,
            "pa_nama": opd.pa_nama if opd else None,
            "pa_nip": opd.pa_nip if opd else None,
        },
        items=rows,
    )
    filename = safe_filename(f"Bukti-Penetapan-{approval.nomor_penetapan}") + (
        ".pdf" if as_pdf else ".html"
    )

    return _finish(html, as_pdf=as_pdf, filename=filename)


# ======================================================================
# Export global per periode / OPD
# ======================================================================
async def _load_period_details(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
) -> list[PengajuanDetail]:
    """Seluruh detail terhitung pada satu periode (opsional per OPD)."""
    query = (
        select(PengajuanDetail)
        .join(PengajuanMaster, PengajuanDetail.id_pengajuan == PengajuanMaster.id)
        .where(
            PengajuanMaster.periode == periode,
            PengajuanDetail.calculated_at.is_not(None),
        )
        .order_by(PengajuanMaster.unit_id, PengajuanDetail.nip)
    )

    if unit_id:
        query = query.where(PengajuanMaster.unit_id == unit_id)

    return list((await db.execute(query)).scalars().all())


async def _recipients_for(
    db: AsyncSession,
    *,
    periode: str,
    nips: Sequence[str],
) -> dict[str, MasterTppRecipient]:
    if not nips:
        return {}

    rows = (
        await db.execute(
            select(MasterTppRecipient).where(
                MasterTppRecipient.periode == periode,
                MasterTppRecipient.nip.in_(list(nips)),
            ),
        )
    ).scalars()

    return {row.nip: row for row in rows}


async def export_bruto_xlsx(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
    actor: User,
) -> tuple[bytes, str, str]:
    """Excel TPP Bruto periode (filter global/OPD)."""
    if unit_id:
        ensure_unit_access(actor, unit_id)

    details = await _load_period_details(db, periode=periode, unit_id=unit_id)
    recipients = await _recipients_for(
        db,
        periode=periode,
        nips=[detail.nip for detail in details],
    )

    rows = [
        _detail_row(detail, recipients.get(detail.nip))
        for detail in details
    ]
    content = build_bruto_workbook(periode=periode, unit_id=unit_id, rows=rows)
    filename = safe_filename(f"TPP-Bruto-{unit_id or 'SEMUA'}-{periode}") + ".xlsx"

    return content, filename, XLSX_MEDIA_TYPE


async def export_disiplin(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str | None,
    as_pdf: bool,
    actor: User,
) -> tuple[bytes | str, str, str]:
    """Export Disiplin Kinerja (.xlsx atau .pdf F4)."""
    if unit_id:
        ensure_unit_access(actor, unit_id)

    details = await _load_period_details(db, periode=periode, unit_id=unit_id)
    recipients = await _recipients_for(
        db,
        periode=periode,
        nips=[detail.nip for detail in details],
    )
    rows = [_detail_row(detail, recipients.get(detail.nip)) for detail in details]

    if as_pdf:
        html = build_discipline(periode=periode, unit_id=unit_id or "SEMUA OPD", items=rows)
        filename = safe_filename(f"Disiplin-Kinerja-{unit_id or 'SEMUA'}-{periode}") + ".pdf"

        return render_pdf(html), filename, PDF_MEDIA_TYPE

    content = build_disiplin_workbook(periode=periode, unit_id=unit_id, rows=rows)
    filename = safe_filename(f"Disiplin-Kinerja-{unit_id or 'SEMUA'}-{periode}") + ".xlsx"

    return content, filename, XLSX_MEDIA_TYPE


async def export_special_final(
    db: AsyncSession,
    *,
    periode: str,
    unit_id: str,
    as_pdf: bool,
    actor: User,
) -> tuple[bytes | str, str, str]:
    """Lampiran C.1 — Master Khusus PPh 21 Final."""
    ensure_unit_access(actor, unit_id)

    rows = list(
        (
            await db.execute(
                select(MasterSpecialFinalTpp)
                .where(
                    MasterSpecialFinalTpp.periode == periode,
                    MasterSpecialFinalTpp.unit_id == unit_id,
                )
                .order_by(MasterSpecialFinalTpp.nip),
            )
        )
        .scalars()
        .all(),
    )
    items = [
        {
            "nip": row.nip,
            "nama": row.nama,
            "kategori": row.kategori,
            "jabatan_dirangkap": row.jabatan_dirangkap,
            "tpp_kriteria": row.tpp_bk + row.tpp_pk + row.tpp_kk + row.tpp_kp,
            "pot_nrb": row.pot_nrb,
            "tarif_pph_final": row.tarif_pph_final,
            "pph21_final": row.pph21_final,
            "tpp_diterima": row.tpp_diterima,
        }
        for row in rows
    ]
    html = build_special_final(periode=periode, unit_id=unit_id, items=items)
    filename = safe_filename(f"Lampiran-C1-{unit_id}-{periode}") + (
        ".pdf" if as_pdf else ".html"
    )

    return _finish(html, as_pdf=as_pdf, filename=filename)
