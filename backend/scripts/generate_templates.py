"""CLI generator template Excel Master Data TPP.

Jalankan dari folder `backend/`:

    python -m scripts.generate_templates
    python -m scripts.generate_templates --out templates
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from app.services.master_import import SPECS, build_template
from app.services.xlsx_besaran import JENIS_JABATAN_CHOICES, generate_besaran_template
from app.services.xlsx_templates import (
    TEMPLATE_FILENAME,
    generate_master_tpp_tariffs_template,
    generate_ptkp_template,
    generate_special_final_template,
)

logger = logging.getLogger("scripts.generate_templates")


def build_parser() -> argparse.ArgumentParser:
    """Bangun parser argumen CLI."""
    parser = argparse.ArgumentParser(
        description="Generator template Excel Master Data TPP (e-TPP ASN Salatiga).",
    )
    parser.add_argument(
        "--out",
        default="templates",
        help="Direktori keluaran template (default: templates).",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point CLI."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(message)s")
    args = build_parser().parse_args(argv)

    output_dir = Path(args.out)
    target = generate_master_tpp_tariffs_template(output_dir)
    ptkp_target = generate_ptkp_template(output_dir)
    special_target = generate_special_final_template(output_dir)
    besaran_targets = {
        jenis: generate_besaran_template(output_dir, jenis) for jenis in JENIS_JABATAN_CHOICES
    }
    master_targets = {module: build_template(module, output_dir) for module in sorted(SPECS)}

    print("=" * 64)
    print("Template berhasil dibuat")
    print(f"  Tarif TPP      : {target}")
    print(f"  PTKP           : {ptkp_target}")
    print(f"  PPh Final (C.1): {special_target}")
    for jenis, path in besaran_targets.items():
        print(f"  Besaran {jenis:<11}: {path}")
    for module, path in master_targets.items():
        print(f"  Master {module:<13}: {path}")
    print(f"  Contoh         : {TEMPLATE_FILENAME} (5 baris contoh)")
    print("=" * 64)

    return 0


if __name__ == "__main__":
    sys.exit(main())
