"""Loader bracket TER (Tarif Efektif Rata-rata) bulanan PP 58/2023.

Dataset resmi Kategori A/B/C tersedia pada `data/ter_pp58_2023.json`
(125 bracket: A=44, B=40, C=41; tarif 0%–34%) dan ditandai
`verified: true`. Loader tetap menolak memuat dataset yang belum
diverifikasi agar tidak terjadi kesalahan kalkulasi PPh 21
(lihat `agents.md` §1.2).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from app.models.system import MasterTerBracket

DATA_DIR = Path(__file__).resolve().parent / "data"
TER_DATASET = DATA_DIR / "ter_pp58_2023.json"

VALID_CATEGORIES = ("A", "B", "C")


class UnverifiedTerDatasetError(RuntimeError):
    """Dilempar saat dataset TER belum diverifikasi namun dipaksa dimuat."""


@dataclass(frozen=True, slots=True)
class TerBracket:
    """Satu lapisan bracket TER bulanan."""

    bruto_min: Decimal
    bruto_max: Decimal | None
    tarif_persen: Decimal


def load_ter_dataset(
    path: Path | None = None,
    *,
    allow_unverified: bool = False,
) -> tuple[dict[str, object], dict[str, list[TerBracket]]]:
    """Baca & validasi dataset TER per kategori.

    Raises:
        UnverifiedTerDatasetError: bila dataset belum `verified` dan
            `allow_unverified` bernilai False.
        ValueError: bila struktur/tarif tidak wajar.
    """
    dataset_path = path or TER_DATASET

    with dataset_path.open(encoding="utf-8") as file:
        payload = json.load(file)

    metadata: dict[str, object] = payload.get("metadata", {})
    raw_brackets: dict[str, list[dict[str, object]]] = payload.get("brackets", {})

    if not metadata.get("verified", False) and not allow_unverified:
        raise UnverifiedTerDatasetError(
            "Dataset TER PP 58/2023 belum terverifikasi. Lengkapi bracket resmi pada "
            f"{dataset_path} dan set 'metadata.verified' = true, atau jalankan seeder "
            "dengan flag --allow-unverified-ter (khusus pengujian)."
        )

    brackets: dict[str, list[TerBracket]] = {}

    for kategori, rows in raw_brackets.items():
        if kategori not in VALID_CATEGORIES:
            raise ValueError(f"Kategori TER tidak dikenal: {kategori}")

        category_brackets: list[TerBracket] = []

        for index, raw in enumerate(rows):
            bruto_min = Decimal(str(raw["bruto_min"]))
            bruto_max_raw = raw.get("bruto_max")
            bruto_max = None if bruto_max_raw is None else Decimal(str(bruto_max_raw))
            tarif = Decimal(str(raw["tarif_persen"]))

            if tarif < 0 or tarif > 100:
                raise ValueError(f"Tarif TER tidak wajar ({kategori} #{index + 1}): {tarif}")

            if bruto_max is not None and bruto_max <= bruto_min:
                raise ValueError(f"Batas atas TER harus > batas bawah ({kategori} #{index + 1})")

            if category_brackets and bruto_min < (category_brackets[-1].bruto_max or bruto_min):
                raise ValueError(f"Bracket TER tidak kontinu ({kategori} #{index + 1})")

            category_brackets.append(
                TerBracket(
                    bruto_min=bruto_min,
                    bruto_max=bruto_max,
                    tarif_persen=tarif,
                )
            )

        brackets[kategori] = category_brackets

    return metadata, brackets


def build_ter_models(
    tahun: int,
    path: Path | None = None,
    *,
    allow_unverified: bool = False,
) -> list[MasterTerBracket]:
    """Bangun objek ORM `MasterTerBracket` siap-insert untuk satu tahun."""
    metadata, brackets = load_ter_dataset(path, allow_unverified=allow_unverified)
    sumber = str(metadata.get("sumber", "PP 58/2023"))

    return [
        MasterTerBracket(
            tahun=tahun,
            kategori=kategori,
            bruto_min=bracket.bruto_min,
            bruto_max=bracket.bruto_max,
            tarif_persen=bracket.tarif_persen,
            sumber=sumber,
        )
        for kategori, rows in brackets.items()
        for bracket in rows
    ]
