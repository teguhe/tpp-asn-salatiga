"""Test integritas dataset TER PP 58/2023 (Kategori A/B/C).

Dataset resmi berisi 125 bracket:
- Kategori A (TK/0, TK/1, K/0) : 44 bracket
- Kategori B (TK/2, TK/3, K/1, K/2) : 40 bracket
- Kategori C (K/3) : 41 bracket
"""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from app.seeds.ter import (
    TER_DATASET,
    UnverifiedTerDatasetError,
    build_ter_models,
    load_ter_dataset,
)

EXPECTED_COUNTS = {"A": 44, "B": 40, "C": 41}


class TestTerDataset:
    def test_dataset_terverifikasi(self) -> None:
        metadata, brackets = load_ter_dataset()

        assert metadata["verified"] is True
        assert set(brackets) == {"A", "B", "C"}

    def test_jumlah_bracket_per_kategori(self) -> None:
        _metadata, brackets = load_ter_dataset()

        assert {kategori: len(rows) for kategori, rows in brackets.items()} == EXPECTED_COUNTS

    def test_kontinuitas_lapisan(self) -> None:
        _metadata, brackets = load_ter_dataset()

        for kategori, rows in brackets.items():
            assert rows[0].bruto_min == Decimal("0"), f"{kategori}: lapisan pertama harus 0"

            for previous, current in zip(rows, rows[1:], strict=False):
                assert current.bruto_min == previous.bruto_max, (
                    f"{kategori}: lapisan tidak kontinu di {current.bruto_min}"
                )

            assert rows[-1].bruto_max is None, f"{kategori}: lapisan terakhir tanpa batas atas"

    def test_tarif_monoton_naik_dan_dalam_rentang(self) -> None:
        _metadata, brackets = load_ter_dataset()

        for kategori, rows in brackets.items():
            rates = [row.tarif_persen for row in rows]

            assert rates == sorted(rates), f"{kategori}: tarif harus monoton naik"
            assert all(Decimal("0") <= rate <= Decimal("100") for rate in rates)
            assert rates[0] == Decimal("0.00")
            assert rates[-1] == Decimal("34.00")

    def test_build_models_menghasilkan_125_baris(self) -> None:
        models = build_ter_models(2026)

        assert len(models) == sum(EXPECTED_COUNTS.values())
        assert {model.kategori for model in models} == {"A", "B", "C"}
        assert all(model.tahun == 2026 for model in models)

    def test_dataset_belum_terverifikasi_ditolak(self, tmp_path: pytest.TempPathFactory) -> None:
        unverified = tmp_path / "ter_unverified.json"  # type: ignore[operator]
        unverified.write_text(
            json.dumps({"metadata": {"verified": False}, "brackets": {}}),
            encoding="utf-8",
        )

        with pytest.raises(UnverifiedTerDatasetError):
            load_ter_dataset(unverified)

    def test_file_dataset_ada(self) -> None:
        assert TER_DATASET.is_file()
