"""Seed data DEMO lokal: penerima TPP, besaran, gaji, kinerja, PTKP → pengajuan.

Khusus pengembangan lokal. Membuat 2 ASN contoh untuk satu OPD/periode,
mengunci PTKP tahun berjalan (bila belum), lalu menjalankan
**Generate Data** + **Proses Hitung** agar UI langsung berisi data.

Contoh:
    python -m scripts.seed_demo_data --periode 2026-12 --unit DINKES --reset

PERINGATAN: `--reset` menghapus pengajuan/penetapan periode+OPD tersebut.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import date
from decimal import Decimal

from app.core.database import dispose_engine, get_session_factory
from app.models.master_data import (
    MasterPerformanceScore,
    MasterSalary,
    MasterTppRecipient,
)
from app.models.pencairan import PencairanApproval, PencairanApprovalItem
from app.models.pengajuan import PengajuanMaster
from app.models.ptkp import MasterPtkpAnnual
from app.models.system import MasterOpd
from app.models.tpp_besaran import MasterTppBesaran
from app.models.user import User
from app.schemas.pengajuan import GenerateRequest
from app.schemas.ptkp import PtkpAnnualCreate
from app.services.pencairan_service import approved_nips
from app.services.pengajuan_service import calculate_pengajuan, generate_pengajuan
from app.services.ptkp_service import create_row, is_locked, lock_ptkp
from sqlalchemy import delete, func, select

DEMO_ASN = (
    {
        "nip": "198501012010011001",
        "nama": "Ahmad Fauzi",
        "jenis_asn": "PNS",
        "golongan": "III/a",
        "jenis_jabatan": "PELAKSANA",
        "nama_jabatan": "Analis Kepegawaian",
        "kode_jabatan": "JAB-ANALIS",
        "kelas_jabatan": 5,
        "npwp": "09.123.456.7-503.000",
        "nomor_rekening": "1023045678",
    },
    {
        "nip": "199003152015032002",
        "nama": "Siti Rahmawati",
        "jenis_asn": "PPPK",
        "golongan": None,
        "jenis_jabatan": "PELAKSANA",
        "nama_jabatan": "Pengelola Keuangan",
        "kode_jabatan": "JAB-KEUANGAN",
        "kelas_jabatan": 5,
        "npwp": None,
        "nomor_rekening": "1023045679",
    },
)

BESARAN = {
    "beban_kerja": Decimal("3600000.00"),
    "prestasi_kerja": Decimal("2700000.00"),
    "kondisi_kerja": Decimal("1800000.00"),
    "kelangkaan_profesi": Decimal("900000.00"),
    "tambahan_beban_kerja": Decimal("0.00"),
    "tambahan_prestasi_kerja": Decimal("0.00"),
    "tambahan_kondisi_kerja": Decimal("0.00"),
    "tambahan_kelangkaan_profesi": Decimal("0.00"),
}


async def get_or_create_actor(db, email: str, name: str) -> User:
    actor = (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()

    if actor is not None:
        return actor

    actor = User(
        email=email,
        full_name=name,
        role="super_admin",
        unit_id=None,
        custom_permissions=[],
        is_active=True,
    )
    db.add(actor)
    await db.flush()

    return actor


async def reset_pengajuan(db, *, periode: str, unit_id: str) -> None:
    """Hapus penetapan & pengajuan periode/OPD (khusus demo)."""
    approval_ids = list(
        (
            await db.execute(
                select(PencairanApproval.id).where(
                    PencairanApproval.periode == periode,
                    PencairanApproval.unit_id == unit_id,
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

    await db.execute(
        delete(PengajuanMaster).where(
            PengajuanMaster.periode == periode,
            PengajuanMaster.unit_id == unit_id,
        ),
    )
    await db.flush()


async def seed(periode: str, unit_id: str, *, reset: bool) -> int:
    session_factory = get_session_factory()
    year = int(periode.split("-")[0])

    async with session_factory() as db:
        opd = await db.get(MasterOpd, unit_id)

        if opd is None:
            raise SystemExit(
                f"OPD '{unit_id}' tidak ditemukan. Jalankan seeder utama "
                "(python -m app.seeds.seed --with-sample-opd) terlebih dahulu.",
            )

        from app.core.config import settings

        actor = await get_or_create_actor(
            db,
            settings.super_admin_email,
            settings.mock_user_name,
        )

        existing = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(PengajuanMaster)
                    .where(
                        PengajuanMaster.periode == periode,
                        PengajuanMaster.unit_id == unit_id,
                    ),
                )
            ).scalar_one(),
        )

        if existing and not reset:
            raise SystemExit(
                f"Sudah ada {existing} pengajuan untuk {unit_id}/{periode}. "
                "Gunakan --reset untuk membuat ulang data demo.",
            )

        if existing:
            await reset_pengajuan(db, periode=periode, unit_id=unit_id)
            print(f"Reset pengajuan {unit_id}/{periode}.")

        # --- PTKP (sebelum lock) ---
        for employee in DEMO_ASN:
            exists = (
                await db.execute(
                    select(MasterPtkpAnnual).where(
                        MasterPtkpAnnual.tahun == year,
                        MasterPtkpAnnual.nip == employee["nip"],
                    ),
                )
            ).scalar_one_or_none()

            if exists is None:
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

        if not await is_locked(db, year):
            await lock_ptkp(db, tahun=year, actor=actor)
            print(f"PTKP {year} dikunci (Hard-Lock Coretax).")

        # --- Penerima, besaran, gaji, kinerja ---
        await db.execute(
            delete(MasterTppRecipient).where(
                MasterTppRecipient.periode == periode,
                MasterTppRecipient.unit_id == unit_id,
            ),
        )
        await db.execute(
            delete(MasterTppBesaran).where(
                MasterTppBesaran.periode == periode,
                MasterTppBesaran.unit_id == unit_id,
            ),
        )
        await db.execute(
            delete(MasterSalary).where(
                MasterSalary.periode == periode,
                MasterSalary.nip.in_([employee["nip"] for employee in DEMO_ASN]),
            ),
        )
        await db.execute(
            delete(MasterPerformanceScore).where(
                MasterPerformanceScore.periode == periode,
                MasterPerformanceScore.nip.in_([employee["nip"] for employee in DEMO_ASN]),
            ),
        )
        await db.flush()

        for employee in DEMO_ASN:
            db.add(
                MasterTppRecipient(
                    periode=periode,
                    nip=employee["nip"],
                    nama=employee["nama"],
                    unit_id=unit_id,
                    jenis_asn=employee["jenis_asn"],
                    golongan=employee["golongan"],
                    jenis_jabatan=employee["jenis_jabatan"],
                    nama_jabatan=employee["nama_jabatan"],
                    kelas_jabatan=employee["kelas_jabatan"],
                    tmt_spmt=date(year, 1, 1),
                    npwp=employee["npwp"],
                    nomor_rekening=employee["nomor_rekening"],
                    raw_payload={"kode_jabatan": employee["kode_jabatan"]},
                ),
            )
            db.add(
                MasterTppBesaran(
                    periode=periode,
                    induk_id=unit_id,
                    unit_id=unit_id,
                    jabatan_id=employee["kode_jabatan"],
                    jenis_jabatan=employee["jenis_jabatan"],
                    nama_unit=opd.nama_unit,
                    nama_jabatan=employee["nama_jabatan"],
                    created_by=actor.id,
                    **BESARAN,
                ),
            )
            db.add(
                MasterSalary(
                    periode=periode,
                    nip=employee["nip"],
                    gaji_pokok=Decimal("4000000.00"),
                    tj_istri=Decimal("400000.00"),
                    tj_anak=Decimal("200000.00"),
                    gaji_bruto=Decimal("4600000.00"),
                    biaya_jabatan=Decimal("230000.00"),
                    iuran_pensiun=Decimal("184000.00"),
                    pph21_gaji=Decimal("250000.00"),
                    bpjs_ppu_gaji=Decimal("46000.00"),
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

        # --- Generate + Proses Hitung ---
        generated = await generate_pengajuan(
            db,
            payload=GenerateRequest(periode=periode, unit_id=unit_id),
            actor=actor,
        )
        calculated = await calculate_pengajuan(
            db,
            master_id=generated.id,
            actor=actor,
            # Data demo: periode sebelumnya belum tentu punya pengajuan terkunci.
            # Pada operasi nyata, Admin OPD wajib mengunci periode sebelumnya.
            force_unclosed_prior_periods=True,
        )

        await db.commit()

        nips = await approved_nips(db, periode=periode, unit_id=unit_id)

        print("=" * 64)
        print(f"OPD           : {opd.unit_id} — {opd.nama_unit}")
        print(f"Periode       : {periode}")
        print(f"Pengajuan ID  : {generated.id} (batch {generated.batch_no})")
        print(f"Detail        : {generated.jumlah_detail} ASN")
        print(f"Diproses      : {calculated.processed} baris")
        print(f"TPP bruto     : Rp {calculated.total_bruto}")
        print(f"PPh 21        : Rp {calculated.total_pph21}")
        print(f"BPJS          : Rp {calculated.total_bpjs_ppu} + {calculated.total_bpjs_apbd}")
        print(f"TPP diterima  : Rp {calculated.total_diterima}")
        print(f"Sudah cair    : {len(nips)} NIP")
        print("=" * 64)

        return generated.id


async def main_async(args: argparse.Namespace) -> int:
    try:
        await seed(args.periode, args.unit, reset=args.reset)
    finally:
        await dispose_engine()

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed data demo alur pengajuan TPP.")
    parser.add_argument("--periode", default="2026-12")
    parser.add_argument("--unit", default="DINKES")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Hapus pengajuan/penetapan periode+OPD lalu buat ulang.",
    )
    args = parser.parse_args(argv)

    return asyncio.run(main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())
