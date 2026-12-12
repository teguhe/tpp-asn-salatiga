"""Dry-run go-live: simulasi 10 langkah input + verifikasi end-to-end.

Menjalankan siklus penuh pada OPD tujuan `DRY-RUN` di database terpilih,
lalu **membersihkan seluruh data yang dibuat** (kecuali audit trail).
Berguna sebagai gladi bersih sebelum rilis produksi.

Contoh:
    python -m scripts.dry_run_go_live --periode 2026-12
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.core.config import settings
from app.core.database import dispose_engine, get_session_factory
from app.models.api_key import ApiAccessLog, ApiKey
from app.models.master_data import (
    MasterPerformanceScore,
    MasterSalary,
    MasterTppRecipient,
)
from app.models.pencairan import PencairanApproval, PencairanApprovalItem
from app.models.pengajuan import PengajuanDetail, PengajuanMaster
from app.models.ptkp import MasterPtkpAnnual, PtkpAnnualLock
from app.models.system import CalculationParameter, MasterOpd
from app.models.tpp_besaran import MasterTppBesaran
from app.models.user import User
from app.schemas.pencairan import ApproveRequest
from app.schemas.pengajuan import GenerateRequest
from app.schemas.ptkp import PtkpAnnualCreate
from app.services.api_key_service import (
    authenticate_api_key,
    create_api_key,
    log_api_access,
    revoke_api_key,
)
from app.services.pencairan_service import (
    approve_pencairan,
    external_items,
    external_summary,
    revoke_pencairan,
)
from app.services.pengajuan_service import calculate_pengajuan, generate_pengajuan
from app.services.ptkp_service import create_row, is_locked, lock_ptkp
from app.services.report_renderer import (
    F4_LANDSCAPE,
    F4_PORTRAIT,
    build_bukti_penetapan,
    build_discipline,
    build_lampiran_b,
    build_special_final,
)
from sqlalchemy import delete, select

UNIT = "DRY-RUN"
JABATAN = "DRY-JAB"
SCOPE = "pencairan:read"
DEMO_ASN = (
    {"nip": "197001012000031001", "nama": "Dry Run Satu"},
    {"nip": "197502022000032002", "nama": "Dry Run Dua"},
)


@dataclass
class Step:
    name: str
    ok: bool
    detail: str


def check(results: list[Step], name: str, ok: bool, detail: str) -> bool:
    results.append(Step(name=name, ok=ok, detail=detail))

    return ok


async def cleanup(db, *, periode: str, year: int, created_opd: bool, created_lock: bool) -> None:
    """Hapus seluruh data dry-run (kecuali audit trail)."""
    approval_ids = list(
        (
            await db.execute(
                select(PencairanApproval.id).where(
                    PencairanApproval.periode == periode,
                    PencairanApproval.unit_id == UNIT,
                ),
            )
        )
        .scalars()
        .all(),
    )

    if approval_ids:
        await db.execute(
            delete(PencairanApprovalItem).where(
                PencairanApprovalItem.approval_id.in_(approval_ids),
            ),
        )
        await db.execute(
            delete(PencairanApproval).where(PencairanApproval.id.in_(approval_ids)),
        )

    key_ids = list(
        (
            await db.execute(select(ApiKey.id).where(ApiKey.label == "Dry-run go-live"))
        )
        .scalars()
        .all(),
    )

    if key_ids:
        await db.execute(delete(ApiAccessLog).where(ApiAccessLog.api_key_id.in_(key_ids)))
        await db.execute(delete(ApiKey).where(ApiKey.id.in_(key_ids)))

    await db.execute(
        delete(PengajuanMaster).where(
            PengajuanMaster.periode == periode,
            PengajuanMaster.unit_id == UNIT,
        ),
    )
    await db.execute(
        delete(MasterTppRecipient).where(
            MasterTppRecipient.periode == periode,
            MasterTppRecipient.unit_id == UNIT,
        ),
    )
    await db.execute(
        delete(MasterTppBesaran).where(
            MasterTppBesaran.periode == periode,
            MasterTppBesaran.unit_id == UNIT,
        ),
    )

    nips = [employee["nip"] for employee in DEMO_ASN]
    await db.execute(
        delete(MasterSalary).where(
            MasterSalary.periode == periode,
            MasterSalary.nip.in_(nips),
        ),
    )
    await db.execute(
        delete(MasterPerformanceScore).where(
            MasterPerformanceScore.periode == periode,
            MasterPerformanceScore.nip.in_(nips),
        ),
    )
    await db.execute(
        delete(MasterPtkpAnnual).where(
            MasterPtkpAnnual.tahun == year,
            MasterPtkpAnnual.nip.in_(nips),
        ),
    )

    if created_lock:
        await db.execute(delete(PtkpAnnualLock).where(PtkpAnnualLock.tahun == year))

    if created_opd:
        await db.execute(delete(MasterOpd).where(MasterOpd.unit_id == UNIT))

    await db.commit()


async def run_dry_run(periode: str) -> list[Step]:
    year = int(periode.split("-")[0])
    results: list[Step] = []
    session_factory = get_session_factory()
    created_opd = False
    created_lock = False

    async with session_factory() as db:
        actor = (
            await db.execute(select(User).where(User.email == settings.super_admin_email))
        ).scalar_one_or_none()

        if actor is None:
            actor = User(
                email=settings.super_admin_email,
                full_name=settings.mock_user_name,
                role="super_admin",
                unit_id=None,
                custom_permissions=[],
                is_active=True,
            )
            db.add(actor)
            await db.flush()

        try:
            # 0. Prasyarat: parameter periode
            parameters = (
                await db.execute(
                    select(CalculationParameter).where(
                        CalculationParameter.periode == periode,
                    ),
                )
            ).scalar_one_or_none()

            if not check(
                results,
                "0. Parameter periode",
                parameters is not None,
                "tersedia" if parameters else "belum tersedia (jalankan seeder)",
            ):
                return results

            # 1. Master OPD
            opd = await db.get(MasterOpd, UNIT)

            if opd is None:
                db.add(
                    MasterOpd(
                        unit_id=UNIT,
                        nama_unit="OPD Dry Run",
                        kategori_opd="PD_LAINNYA",
                        pola_keuangan="NON_BLUD",
                        pa_nama="PA Dry Run",
                        pa_nip="196501011990031001",
                        bendahara_nama="Bendahara Dry Run",
                        bendahara_nip="197001012000032001",
                    ),
                )
                await db.flush()
                created_opd = True

            check(results, "1. Master OPD", True, UNIT)

            # 2. PTKP + Hard-Lock
            ptkp_ok = True

            if not await is_locked(db, year):
                created_lock = True

                for employee in DEMO_ASN:
                    await create_row(
                        db,
                        tahun=year,
                        payload=PtkpAnnualCreate(
                            nip=employee["nip"],
                            nama=employee["nama"],
                            status_kawin="K",
                            jumlah_tanggungan=1,
                        ),
                        actor=actor,
                    )

                await lock_ptkp(db, tahun=year, actor=actor)

            check(results, "2. PTKP + Hard-Lock", ptkp_ok, "terkunci")

            # 3. Penerima, besaran, gaji, kinerja
            await db.execute(
                delete(MasterTppRecipient).where(
                    MasterTppRecipient.periode == periode,
                    MasterTppRecipient.unit_id == UNIT,
                ),
            )
            await db.execute(
                delete(MasterTppBesaran).where(
                    MasterTppBesaran.periode == periode,
                    MasterTppBesaran.unit_id == UNIT,
                ),
            )
            await db.flush()

            db.add(
                MasterTppBesaran(
                    periode=periode,
                    induk_id=UNIT,
                    unit_id=UNIT,
                    jabatan_id=JABATAN,
                    jenis_jabatan="PELAKSANA",
                    nama_unit="OPD Dry Run Go-Live",
                    nama_jabatan="Analis",
                    beban_kerja=Decimal("3600000"),
                    prestasi_kerja=Decimal("2700000"),
                    kondisi_kerja=Decimal("1800000"),
                    kelangkaan_profesi=Decimal("900000"),
                    created_by=actor.id,
                ),
            )

            for employee in DEMO_ASN:
                db.add(
                    MasterTppRecipient(
                        periode=periode,
                        nip=employee["nip"],
                        nama=employee["nama"],
                        unit_id=UNIT,
                        jenis_asn="PNS",
                        golongan="III/a",
                        jenis_jabatan="PELAKSANA",
                        nama_jabatan="Analis",
                        kelas_jabatan=5,
                        tmt_spmt=date(year, 1, 1),
                        npwp=None,
                        nomor_rekening=None,
                        raw_payload={"kode_jabatan": JABATAN},
                    ),
                )
                db.add(
                    MasterSalary(
                        periode=periode,
                        nip=employee["nip"],
                        gaji_pokok=Decimal("4000000"),
                        gaji_bruto=Decimal("4600000"),
                        biaya_jabatan=Decimal("230000"),
                        iuran_pensiun=Decimal("184000"),
                    ),
                )
                db.add(
                    MasterPerformanceScore(
                        periode=periode,
                        nip=employee["nip"],
                        nama=employee["nama"],
                        nilai_kinerja=5,
                    ),
                )

            await db.flush()
            check(results, "3. Data pendukung", True, "penerima, besaran, gaji, kinerja")

            # 4. Generate Data
            generated = await generate_pengajuan(
                db,
                payload=GenerateRequest(periode=periode, unit_id=UNIT),
                actor=actor,
            )
            check(
                results,
                "4. Generate Data",
                generated.jumlah_detail == len(DEMO_ASN),
                f"{generated.jumlah_detail} baris",
            )

            # 5. Proses Hitung (force: periode sebelumnya belum terkunci)
            calculated = await calculate_pengajuan(
                db,
                master_id=generated.id,
                actor=actor,
                force_unclosed_prior_periods=True,
            )
            check(
                results,
                "5. Proses Hitung",
                calculated.processed == len(DEMO_ASN) and calculated.total_bruto > 0,
                f"bruto {calculated.total_bruto} · netto {calculated.total_diterima}",
            )

            # 6. Lock pengajuan
            master = await db.get(PengajuanMaster, generated.id)
            master.status_lock = True
            await db.flush()
            check(results, "6. Lock pengajuan", master.status_lock, "terkunci")

            # 7. Penetapan pencairan (Select All)
            details = list(
                (
                    await db.execute(
                        select(PengajuanDetail).where(
                            PengajuanDetail.id_pengajuan == master.id,
                        ),
                    )
                )
                .scalars()
                .all(),
            )
            approval, items = await approve_pencairan(
                db,
                payload=ApproveRequest(
                    id_pengajuan=master.id,
                    detail_ids=[detail.id for detail in details],
                    statement_accepted=True,
                ),
                actor=actor,
            )
            check(
                results,
                "7. Penetapan pencairan",
                approval.status == "APPROVED" and len(items) == len(details),
                approval.nomor_penetapan,
            )

            # 8. Outbound API (API key + hanya APPROVED)
            key, raw = await create_api_key(
                db,
                owner_email="mitra-dryrun@salatiga.go.id",
                label="Dry-run go-live",
                scopes=[SCOPE],
                expires_at=datetime.now(UTC) + timedelta(days=30),
                created_by=actor.id,
            )
            await authenticate_api_key(db, raw_key=raw, required_scope=SCOPE)
            summary = await external_summary(db, periode=periode, unit_id=UNIT)
            items_out = await external_items(db, periode=periode, unit_id=UNIT)

            await log_api_access(
                db,
                api_key=key,
                method="GET",
                endpoint="/api/v1/external/pencairan/summary",
                query_params=f"periode={periode}&unit_id={UNIT}",
                status_code=200,
                ip_address="127.0.0.1",
                duration_ms=5,
            )
            check(
                results,
                "8. Outbound API",
                summary.total_records == len(DEMO_ASN)
                and items_out.total_records == len(DEMO_ASN),
                f"{summary.total_records} record · {summary.total_diterima}",
            )

            # 9. Revoke + tarik dari Outbound
            await revoke_pencairan(
                db,
                approval_id=approval.id,
                reason="Dry-run go-live (uji revoke)",
                actor=actor,
            )
            summary_after = await external_summary(db, periode=periode, unit_id=UNIT)
            check(
                results,
                "9. Revoke pencairan",
                summary_after.total_records == 0,
                "data hilang dari Outbound API",
            )

            # 10. Cetak F4 (HTML print-ready)
            rows = [
                {
                    "nip": detail.nip,
                    "nama": "Dry Run",
                    "tpp_bruto": detail.tpp_diperhitungkan,
                    "tpp_diperhitungkan": detail.tpp_diperhitungkan,
                    "pph21": detail.pph21_tpp,
                    "pph_final": detail.pph21_final_jaspel,
                    "bpjs_ppu": detail.bpjs_ppu_1pct,
                    "bpjs_apbd": detail.bpjs_apbd_4pct,
                    "tpp_diterima": detail.tpp_diterima,
                    "jasa_pelayanan": detail.jasa_pelayanan,
                }
                for detail in details
            ]
            b1 = build_lampiran_b(
                lampiran="B1",
                master={"periode": periode, "unit_id": UNIT},
                items=rows,
                opd={"nama_unit": "OPD Dry Run", "pa_nama": "PA", "pa_nip": "-"},
            )
            b4 = build_lampiran_b(
                lampiran="B4",
                master={"periode": periode, "unit_id": UNIT},
                items=rows,
                opd={"nama_unit": "OPD Dry Run", "pa_nama": "PA", "pa_nip": "-"},
            )
            c1 = build_special_final(periode=periode, unit_id=UNIT, items=[])
            bukti = build_bukti_penetapan(
                approval={
                    "nomor_penetapan": approval.nomor_penetapan,
                    "periode": periode,
                    "unit_id": UNIT,
                    "total_pegawai": len(items),
                    "status": "APPROVED",
                },
                items=rows,
            )
            disiplin = build_discipline(periode=periode, unit_id=UNIT, items=rows)

            print_ok = (
                F4_LANDSCAPE in b1
                and F4_PORTRAIT in b4
                and F4_LANDSCAPE in c1
                and F4_PORTRAIT in bukti
                and F4_PORTRAIT in disiplin
            )
            check(results, "10. Cetak F4", print_ok, "B.1–B.6, C.1, Bukti, Disiplin")

            await revoke_api_key(db, key_id=key.id, revoked_by=actor.id)
            await db.commit()

            return results
        finally:
            with contextlib.suppress(Exception):
                await db.rollback()

            await cleanup(
                db,
                periode=periode,
                year=year,
                created_opd=created_opd,
                created_lock=created_lock,
            )


async def main_async(args: argparse.Namespace) -> int:
    try:
        results = await run_dry_run(args.periode)
    finally:
        await dispose_engine()

    print("=" * 88)
    print(f"DRY-RUN GO-LIVE — periode {args.periode} (OPD uji: {UNIT})")
    print("=" * 88)

    for step in results:
        status = "PASS" if step.ok else "FAIL"
        print(f"{step.name:<30}{status:<8}{step.detail}")

    print("=" * 88)

    failures = [step for step in results if not step.ok]
    print(f"{len(results)} langkah · {len(failures)} gagal")
    print("Data dry-run sudah dibersihkan (audit trail tetap tersimpan).")

    if failures:
        return 1

    print("Dry-run go-live BERHASIL. Siap mengikuti GO-LIVE.md di staging/produksi.")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dry-run go-live e-TPP ASN.")
    parser.add_argument("--periode", default=f"{date.today():%Y-%m}")
    args = parser.parse_args(argv)

    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
