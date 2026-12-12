"""Test utilitas pajak: PTKP, kategori TER, lookup TER, dan Pasal 17."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.services.tax_engine import (
    Pph17Bracket,
    TerBracket,
    build_pph17_brackets,
    build_ter_brackets,
    calc_pph17,
    find_ter_rate,
    floor_ribuan,
    floor_rupiah,
    normalize_dependents,
    percent_of,
    ptkp_annual,
    quantize_money,
    ter_category,
)


class TestPtkp:
    @pytest.mark.parametrize(
        ("status", "tanggungan", "expected"),
        [
            ("TK", 0, 54_000_000),
            ("TK", 1, 58_500_000),
            ("TK", 2, 63_000_000),
            ("TK", 3, 67_500_000),
            ("K", 0, 58_500_000),
            ("K", 1, 63_000_000),
            ("K", 2, 67_500_000),
            ("K", 3, 72_000_000),
        ],
    )
    def test_ptkp_tahunan(self, status: str, tanggungan: int, expected: int) -> None:
        assert ptkp_annual(status, tanggungan) == Decimal(expected)

    def test_tanggungan_dibatasi(self) -> None:
        assert normalize_dependents(9) == 3
        assert normalize_dependents(-2) == 0
        assert ptkp_annual("K", 9) == Decimal(72_000_000)


class TestTerCategory:
    @pytest.mark.parametrize(
        ("status", "tanggungan", "expected"),
        [
            ("TK", 0, "A"),
            ("TK", 1, "A"),
            ("K", 0, "A"),
            ("TK", 2, "B"),
            ("TK", 3, "B"),
            ("K", 1, "B"),
            ("K", 2, "B"),
            ("K", 3, "C"),
        ],
    )
    def test_pemetaan_kategori(self, status: str, tanggungan: int, expected: str) -> None:
        assert ter_category(status, tanggungan) == expected


class TestFindTerRate:
    BRACKETS = (
        TerBracket(Decimal("0"), Decimal("5000000"), Decimal("0")),
        TerBracket(Decimal("5000000"), Decimal("10000000"), Decimal("5")),
        TerBracket(Decimal("10000000"), None, Decimal("10")),
    )

    @pytest.mark.parametrize(
        ("bruto", "expected"),
        [
            (Decimal("0"), 0),
            (Decimal("2500000"), 0),
            (Decimal("5000000"), 0),
            (Decimal("5000001"), 5),
            (Decimal("10000000"), 5),
            (Decimal("10000001"), 10),
            (Decimal("999999999"), 10),
        ],
    )
    def test_lookup(self, bruto: Decimal, expected: int) -> None:
        assert find_ter_rate(bruto, self.BRACKETS) == Decimal(expected)

    def test_kosong_ditolak(self) -> None:
        with pytest.raises(ValueError):
            find_ter_rate(Decimal("1000000"), ())


class TestCalcPph17:
    BRACKETS = (
        Pph17Bracket(Decimal("0"), Decimal("60000000"), Decimal("5")),
        Pph17Bracket(Decimal("60000000"), Decimal("250000000"), Decimal("15")),
        Pph17Bracket(Decimal("250000000"), Decimal("500000000"), Decimal("25")),
        Pph17Bracket(Decimal("500000000"), Decimal("5000000000"), Decimal("30")),
        Pph17Bracket(Decimal("5000000000"), None, Decimal("35")),
    )

    def test_pkp_nol(self) -> None:
        assert calc_pph17(Decimal("0"), self.BRACKETS) == Decimal("0")

    def test_lapisan_pertama(self) -> None:
        assert calc_pph17(Decimal("11000000"), self.BRACKETS) == Decimal("550000")

    def test_dua_lapisan(self) -> None:
        # 60 jt × 5% + 1 jt × 15%
        assert calc_pph17(Decimal("61000000"), self.BRACKETS) == Decimal("3150000")

    def test_empat_lapisan(self) -> None:
        # 60jt×5% + 190jt×15% + 250jt×25% + 50jt×30%
        assert calc_pph17(Decimal("550000000"), self.BRACKETS) == Decimal("109000000")

    def test_lapisan_teratas(self) -> None:
        # 6 M: 60jt×5% + 190jt×15% + 250jt×25% + 4.5M×30% + 1M×35%
        assert calc_pph17(Decimal("6000000000"), self.BRACKETS) == Decimal("1794000000")

    def test_kosong_ditolak(self) -> None:
        with pytest.raises(ValueError):
            calc_pph17(Decimal("1000000"), ())


class TestRounding:
    def test_floor_ribuan(self) -> None:
        assert floor_ribuan(Decimal("11999999")) == Decimal("11999000")
        assert floor_ribuan(Decimal("11000999")) == Decimal("11000000")
        assert floor_ribuan(Decimal("1000")) == Decimal("1000")

    def test_floor_rupiah(self) -> None:
        assert floor_rupiah(Decimal("277777.75")) == Decimal("277777")
        assert floor_rupiah(Decimal("1500000.99")) == Decimal("1500000")

    def test_quantize_money(self) -> None:
        assert quantize_money(Decimal("0.005")) == Decimal("0.01")
        assert quantize_money(Decimal("1000.004")) == Decimal("1000.00")

    def test_percent_of(self) -> None:
        assert percent_of(Decimal("10000000"), Decimal("70")) == Decimal("7000000")


class TestBuilders:
    def test_build_ter_brackets(self) -> None:
        brackets = build_ter_brackets(
            [
                {"bruto_min": "0.00", "bruto_max": "5400000.00", "tarif_persen": "0.00"},
                {"bruto_min": "5400000.00", "bruto_max": None, "tarif_persen": "0.25"},
            ],
        )

        assert len(brackets) == 2
        assert brackets[0].bruto_max == Decimal("5400000.00")
        assert brackets[1].bruto_max is None

    def test_build_pph17_brackets(self) -> None:
        brackets = build_pph17_brackets(
            [{"pkp_min": "0", "pkp_max": "60000000", "tarif_persen": "5"}],
        )

        assert brackets[0].tarif_persen == Decimal("5")
