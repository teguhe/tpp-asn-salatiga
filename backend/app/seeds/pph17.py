"""Loader bracket tarif progresif Pasal 17 UU HPP dari dataset JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from app.models.system import MasterPph17Bracket

DATA_DIR = Path(__file__).resolve().parent / "data"
PPh17_DATASET = DATA_DIR / "pph17_uu_hpp.json"


@dataclass(frozen=True, slots=True)
class TaxBracket:
    """Satu lapisan bracket pajak progresif."""

    pkp_min: Decimal
    pkp_max: Decimal | None
    tarif_persen: Decimal


def load_pph17_dataset(path: Path | None = None) -> tuple[dict[str, object], list[TaxBracket]]:
    """Baca dataset Pasal 17 dan validasi kontinuitas bracket."""
    dataset_path = path or PPh17_DATASET

    with dataset_path.open(encoding="utf-8") as file:
        payload = json.load(file)

    metadata: dict[str, object] = payload.get("metadata", {})
    raw_brackets: list[dict[str, object]] = payload.get("brackets", [])

    if not raw_brackets:
        raise ValueError(f"Dataset Pasal 17 kosong: {dataset_path}")

    brackets: list[TaxBracket] = []

    for index, raw in enumerate(raw_brackets):
        pkp_min = Decimal(str(raw["pkp_min"]))
        pkp_max_raw = raw.get("pkp_max")
        pkp_max = None if pkp_max_raw is None else Decimal(str(pkp_max_raw))
        tarif = Decimal(str(raw["tarif_persen"]))

        if tarif < 0 or tarif > 100:
            raise ValueError(f"Tarif tidak wajar pada bracket #{index + 1}: {tarif}")

        if pkp_max is not None and pkp_max <= pkp_min:
            raise ValueError(f"Batas atas harus > batas bawah pada bracket #{index + 1}")

        if brackets and pkp_min < (brackets[-1].pkp_max or pkp_min):
            raise ValueError(f"Bracket tidak kontinu/tumpang tindih pada indeks #{index + 1}")

        brackets.append(TaxBracket(pkp_min=pkp_min, pkp_max=pkp_max, tarif_persen=tarif))

    return metadata, brackets


def build_pph17_models(tahun: int, path: Path | None = None) -> list[MasterPph17Bracket]:
    """Bangun objek ORM `MasterPph17Bracket` siap-insert untuk satu tahun."""
    metadata, brackets = load_pph17_dataset(path)
    sumber = str(metadata.get("sumber", "UU HPP Pasal 17"))

    return [
        MasterPph17Bracket(
            tahun=tahun,
            pkp_min=bracket.pkp_min,
            pkp_max=bracket.pkp_max,
            tarif_persen=bracket.tarif_persen,
            sumber=sumber,
        )
        for bracket in brackets
    ]
