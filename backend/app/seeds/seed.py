"""CLI seeder data regulasi & referensi 2026 (idempotent).

Contoh pemakaian (dari folder `backend/`):

    python -m app.seeds.seed --dry-run
    python -m app.seeds.seed
    python -m app.seeds.seed --with-ter --allow-unverified-ter   # khusus uji
    python -m app.seeds.seed --with-sample-opd

Seeder bersifat idempotent: data tahun berjalan dihapus lalu ditulis ulang
dalam satu transaksi.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from dataclasses import dataclass, field

from app.seeds import defaults, pph17, ter

logger = logging.getLogger("app.seeds")


@dataclass(slots=True)
class SeedPlan:
    """Rencana data yang akan ditulis ke database."""

    year: int
    max_period: str
    system_settings: list[object] = field(default_factory=list)
    calculation_parameters: list[object] = field(default_factory=list)
    pph17_brackets: list[object] = field(default_factory=list)
    ter_brackets: list[object] = field(default_factory=list)
    master_opd: list[object] = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        return {
            "system_settings": len(self.system_settings),
            "calculation_parameters": len(self.calculation_parameters),
            "pph17_brackets": len(self.pph17_brackets),
            "ter_brackets": len(self.ter_brackets),
            "master_opd": len(self.master_opd),
        }


def build_plan(
    year: int,
    max_period: str,
    *,
    with_ter: bool,
    allow_unverified_ter: bool,
    with_sample_opd: bool,
) -> SeedPlan:
    """Susun rencana seeding tanpa menyentuh database."""
    plan = SeedPlan(year=year, max_period=max_period)

    plan.system_settings = defaults.build_system_settings(max_period)
    plan.calculation_parameters = defaults.build_calculation_parameters(year)
    plan.pph17_brackets = pph17.build_pph17_models(year)

    if with_ter:
        try:
            plan.ter_brackets = ter.build_ter_models(
                year,
                allow_unverified=allow_unverified_ter,
            )
        except ter.UnverifiedTerDatasetError as exc:
            logger.warning("Melewati seeding TER: %s", exc)
    else:
        logger.info("Seeding TER dilewati (gunakan --with-ter untuk memuat).")

    if with_sample_opd:
        plan.master_opd = defaults.build_sample_opd()

    return plan


async def apply_plan(plan: SeedPlan) -> None:
    """Tulis rencana ke database dalam satu transaksi (idempotent)."""
    from sqlalchemy import delete

    from app.core.database import get_session_factory
    from app.models.system import (
        CalculationParameter,
        MasterOpd,
        MasterPph17Bracket,
        MasterTerBracket,
        SystemSetting,
    )

    session_factory = get_session_factory()

    async with session_factory() as session:
        try:
            if plan.system_settings:
                keys = [setting.key for setting in plan.system_settings]  # type: ignore[attr-defined]
                await session.execute(delete(SystemSetting).where(SystemSetting.key.in_(keys)))
                session.add_all(plan.system_settings)

            if plan.calculation_parameters:
                await session.execute(
                    delete(CalculationParameter).where(
                        CalculationParameter.periode.like(f"{plan.year}-%")
                    )
                )
                session.add_all(plan.calculation_parameters)

            if plan.pph17_brackets:
                await session.execute(
                    delete(MasterPph17Bracket).where(MasterPph17Bracket.tahun == plan.year)
                )
                session.add_all(plan.pph17_brackets)

            if plan.ter_brackets:
                await session.execute(
                    delete(MasterTerBracket).where(MasterTerBracket.tahun == plan.year)
                )
                session.add_all(plan.ter_brackets)

            if plan.master_opd:
                unit_ids = [opd.unit_id for opd in plan.master_opd]  # type: ignore[attr-defined]
                await session.execute(delete(MasterOpd).where(MasterOpd.unit_id.in_(unit_ids)))
                session.add_all(plan.master_opd)

            await session.commit()
        except Exception:
            await session.rollback()
            raise

    logger.info("Seeding selesai: %s", plan.summary())


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Seeder data regulasi & referensi e-TPP ASN 2026.",
    )
    parser.add_argument("--year", type=int, default=defaults.DEFAULT_YEAR, help="Tahun regulasi.")
    parser.add_argument(
        "--max-period",
        default=defaults.DEFAULT_MAX_PERIOD,
        help="Periode maksimal (YYYY-MM).",
    )
    parser.add_argument("--with-ter", action="store_true", help="Muat bracket TER PP 58/2023.")
    parser.add_argument(
        "--allow-unverified-ter",
        action="store_true",
        help="Paksa muat TER meski dataset belum diverifikasi (khusus pengujian).",
    )
    parser.add_argument(
        "--with-sample-opd",
        action="store_true",
        help="Seed contoh master OPD untuk pengembangan.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Tampilkan ringkasan rencana tanpa menulis ke database.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    args = _parse_args(argv)

    plan = build_plan(
        year=args.year,
        max_period=args.max_period,
        with_ter=args.with_ter,
        allow_unverified_ter=args.allow_unverified_ter,
        with_sample_opd=args.with_sample_opd,
    )

    summary = plan.summary()

    print("=" * 60)
    print(f"Rencana seeding e-TPP ASN — tahun {plan.year}")
    print(f"Periode maksimal          : {plan.max_period}")
    for key, value in summary.items():
        print(f"{key:<25}: {value}")
    print("=" * 60)

    if args.dry_run:
        print("[dry-run] Tidak ada perubahan yang ditulis ke database.")
        return 0

    asyncio.run(apply_plan(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
