"""Pemeriksa kesiapan go-live e-TPP ASN terhadap database produksi.

Memeriksa kelengkapan data master, konfigurasi keamanan, dan status
operasional sebelum aplikasi dirilis. Exit code 1 bila ada status FAIL.

Contoh:
    python -m scripts.check_go_live --periode 2026-12
    python -m scripts.check_go_live --periode 2026-12 --json artifacts/go-live.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from app.core.config import settings
from app.core.database import dispose_engine, get_session_factory
from app.models.api_key import ApiKey
from app.models.audit import BackupLog
from app.models.master_data import MasterTppRecipient
from app.models.ptkp import MasterPtkpAnnual, PtkpAnnualLock
from app.models.system import (
    CalculationParameter,
    MasterOpd,
    MasterPph17Bracket,
    MasterTerBracket,
    MasterTppTariff,
    SystemSetting,
)
from app.models.tpp_besaran import MasterTppBesaran
from app.models.user import User
from sqlalchemy import func, select, text

PASS = "PASS"  # noqa: S105 - status literal, bukan kredensial
WARN = "WARN"
FAIL = "FAIL"

DEFAULT_SECRET_MARKERS = (
    "ganti_dengan",
    "ubah_password",
    "changeme",
    "secret-key",
    "insecure",
)


@dataclass
class CheckResult:
    """Hasil satu pemeriksaan kesiapan."""

    name: str
    status: str
    detail: str


def result(name: str, status: str, detail: str) -> CheckResult:
    return CheckResult(name=name, status=status, detail=detail)


async def scalar_count(db, model, *conditions) -> int:  # noqa: ANN001
    query = select(func.count()).select_from(model)

    if conditions:
        query = query.where(*conditions)

    return int((await db.execute(query)).scalar_one())


async def run_checks(periode: str) -> list[CheckResult]:
    year = int(periode.split("-")[0])
    month = int(periode.split("-")[1])
    results: list[CheckResult] = []
    session_factory = get_session_factory()

    async with session_factory() as db:
        # 1. Migrasi Alembic
        try:
            revision = (
                await db.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
            ).scalar_one()

            results.append(result("Migrasi Alembic", PASS, f"revisi {revision}"))
        except Exception as exc:  # noqa: BLE001
            results.append(result("Migrasi Alembic", FAIL, f"tidak terbaca: {exc}"))

        # 2. Master OPD
        opd_count = await scalar_count(db, MasterOpd)
        results.append(
            result(
                "Master OPD",
                PASS if opd_count > 0 else FAIL,
                f"{opd_count} OPD terdaftar",
            ),
        )

        # 3. Parameter perhitungan periode target
        parameter_count = await scalar_count(
            db,
            CalculationParameter,
            CalculationParameter.periode == periode,
        )
        results.append(
            result(
                f"Parameter periode {periode}",
                PASS if parameter_count > 0 else FAIL,
                "tersedia" if parameter_count else "belum tersedia",
            ),
        )

        # 4. Dataset TER & PPh 17
        ter_count = await scalar_count(db, MasterTerBracket, MasterTerBracket.tahun == year)
        pph17_count = await scalar_count(db, MasterPph17Bracket, MasterPph17Bracket.tahun == year)
        results.append(
            result(
                f"Dataset TER {year}",
                PASS if ter_count > 0 else FAIL,
                f"{ter_count} bracket",
            ),
        )
        results.append(
            result(
                f"Dataset PPh 17 {year}",
                PASS if pph17_count > 0 else FAIL,
                f"{pph17_count} bracket",
            ),
        )

        # 5. Tarif referensi & besaran operasional
        tariff_count = await scalar_count(db, MasterTppTariff, MasterTppTariff.tahun == year)
        results.append(
            result(
                f"Tarif TPP referensi {year}",
                PASS if tariff_count > 0 else WARN,
                f"{tariff_count} baris",
            ),
        )

        besaran_count = await scalar_count(
            db,
            MasterTppBesaran,
            MasterTppBesaran.periode == periode,
        )
        results.append(
            result(
                f"Besaran TPP {periode}",
                PASS if besaran_count > 0 else FAIL,
                f"{besaran_count} baris",
            ),
        )

        # 6. Penerima TPP periode target
        recipient_count = await scalar_count(
            db,
            MasterTppRecipient,
            MasterTppRecipient.periode == periode,
        )
        results.append(
            result(
                f"Penerima TPP {periode}",
                PASS if recipient_count > 0 else FAIL,
                f"{recipient_count} NIP",
            ),
        )

        # 7. PTKP tahunan + Hard-Lock
        ptkp_count = await scalar_count(db, MasterPtkpAnnual, MasterPtkpAnnual.tahun == year)
        lock = await db.get(PtkpAnnualLock, year)
        locked = bool(lock and lock.is_locked)

        results.append(
            result(
                f"PTKP {year}",
                PASS if ptkp_count > 0 and locked else FAIL,
                f"{ptkp_count} baris · {'terkunci' if locked else 'BELUM TERKUNCI'}",
            ),
        )

        # 8. Super Admin aktif
        admin_count = await scalar_count(
            db,
            User,
            User.role == "super_admin",
            User.is_active.is_(True),
        )
        results.append(
            result(
                "Super Admin aktif",
                PASS if admin_count > 0 else FAIL,
                f"{admin_count} akun",
            ),
        )

        # 9. Periode maksimal >= periode target
        max_period = (
            await db.execute(
                select(SystemSetting.value_text).where(SystemSetting.key == "max_period"),
            )
        ).scalar_one_or_none()

        if max_period:
            results.append(
                result(
                    "Periode Maksimal",
                    PASS if max_period >= periode else FAIL,
                    f"max {max_period} vs target {periode}",
                ),
            )
        else:
            results.append(result("Periode Maksimal", FAIL, "setting belum di-seed"))

        # 10. Maintenance mode nonaktif
        maintenance_row = (
            await db.execute(
                select(SystemSetting.value_json).where(
                    SystemSetting.key == "maintenance_mode",
                ),
            )
        ).scalar_one_or_none()
        maintenance_enabled = bool(
            isinstance(maintenance_row, dict) and maintenance_row.get("enabled"),
        )
        results.append(
            result(
                "Maintenance Mode",
                PASS if not maintenance_enabled else WARN,
                "nonaktif" if not maintenance_enabled else "MASIH AKTIF saat rilis",
            ),
        )

        # 11. API key Outbound aktif (mitra)
        api_key_count = await scalar_count(db, ApiKey, ApiKey.is_active.is_(True))
        results.append(
            result(
                "API Key Outbound aktif",
                PASS if api_key_count > 0 else WARN,
                f"{api_key_count} key",
            ),
        )

        # 12. Backup terakhir sukses
        last_backup = (
            await db.execute(
                select(BackupLog).where(BackupLog.status == "SUCCESS").order_by(
                    BackupLog.created_at.desc(),
                ),
            )
        ).scalars().first()

        results.append(
            result(
                "Backup terenkripsi",
                PASS if last_backup else WARN,
                (
                    f"{last_backup.filename} ({last_backup.created_at:%d/%m/%Y %H:%M})"
                    if last_backup
                    else "belum ada backup sukses"
                ),
            ),
        )

    # --- Konfigurasi aplikasi (tanpa DB) ---
    production = settings.is_production
    secret = settings.secret_key or ''
    secret_lower = secret.lower()

    results.append(
        result(
            "APP_ENV",
            PASS if production else WARN,
            settings.app_env,
        ),
    )

    default_secret = any(marker in secret_lower for marker in DEFAULT_SECRET_MARKERS)
    secret_problem = default_secret or len(secret) < 32
    secret_detail = (
        "default/terlalu pendek" if secret_problem else f"{len(secret)} karakter"
    )
    results.append(
        result(
            "SECRET_KEY",
            FAIL if secret_problem else PASS,
            secret_detail,
        ),
    )

    mock_firebase = bool(settings.firebase_mock_mode)
    results.append(
        result(
            "Firebase Mock",
            FAIL if production and mock_firebase else WARN if mock_firebase else PASS,
            "AKTIF" if mock_firebase else "nonaktif",
        ),
    )

    encryption_key = settings.app_master_encryption_key or ""
    results.append(
        result(
            "APP_MASTER_ENCRYPTION_KEY",
            PASS if encryption_key else WARN,
            "diisi" if encryption_key else "kosong (fallback SHA-256 SECRET_KEY)",
        ),
    )

    debug = bool(settings.debug)
    results.append(result("DEBUG", WARN if debug and production else PASS, str(debug)))

    # Validasi periode 13/14 hanya bila max_period mengizinkan.
    if month > 12:
        results.append(
            result(
                "Periode khusus 13/14",
                WARN,
                "pastikan max_period diset minimal sama (periode 13/14)",
            ),
        )

    return results


async def collect_checks(periode: str) -> list[CheckResult]:
    """Jalankan pemeriksaan lalu tutup engine."""
    try:
        return await run_checks(periode)
    finally:
        await dispose_engine()


def report(checks: list[CheckResult], args: argparse.Namespace) -> int:
    """Cetak tabel hasil & simpan laporan JSON (operasi sinkron)."""
    print("=" * 86)
    print(f"{'PEMERIKSAAN':<34}{'STATUS':<8}{'DETAIL'}")
    print("=" * 86)

    for check in checks:
        print(f"{check.name:<34}{check.status:<8}{check.detail}")

    print("=" * 86)

    failures = [check for check in checks if check.status == FAIL]
    warnings = [check for check in checks if check.status == WARN]
    print(f"Total {len(checks)} pemeriksaan · {len(failures)} FAIL · {len(warnings)} WARN")

    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "periode": args.periode,
                    "generated_at": date.today().isoformat(),
                    "checks": [asdict(check) for check in checks],
                    "failures": len(failures),
                    "warnings": len(warnings),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"Laporan JSON: {target.resolve()}")

    if failures:
        print("\nPerbaiki item FAIL sebelum go-live:")
        for check in failures:
            print(f" - {check.name}: {check.detail}")

        return 1

    print("\nSiap go-live (tinjau item WARN sesuai kebutuhan).")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Checklist kesiapan go-live e-TPP ASN.")
    parser.add_argument("--periode", default=f"{date.today():%Y-%m}")
    parser.add_argument("--json", default=None, help="Simpan laporan JSON ke path ini.")
    args = parser.parse_args(argv)

    checks = asyncio.run(collect_checks(args.periode))

    return report(checks, args)


if __name__ == "__main__":
    sys.exit(main())
