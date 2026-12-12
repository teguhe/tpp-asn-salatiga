"""Utilitas pajak: PTKP tahunan, TER bulanan (PP 58/2023), dan Pasal 17 UU HPP.

Seluruh perhitungan WAJIB memakai `Decimal` (dilarang `float`) sesuai
`agents.md` §1.2. Pembulatan:
- PPh 21 TER: floor ke rupiah penuh (`floor(Bruto × %TER)`).
- PKP: floor ke ribuan penuh.
- Nominal akhir: `ROUND_HALF_UP` 2 desimal.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")
THOUSAND = Decimal("1000")
MONEY_QUANT = Decimal("0.01")

# PTKP tahunan dasar (UU HPP): TK/0 = 54 jt, tambahan 4,5 jt per tanggungan.
PTKP_BASE_TK = Decimal("54000000")
PTKP_BASE_K = Decimal("58500000")
PTKP_PER_DEPENDENT = Decimal("4500000")
MAX_DEPENDENTS = 3


@dataclass(frozen=True, slots=True)
class TerBracket:
    """Satu lapisan TER bulanan."""

    bruto_min: Decimal
    bruto_max: Decimal | None
    tarif_persen: Decimal


@dataclass(frozen=True, slots=True)
class Pph17Bracket:
    """Satu lapisan tarif progresif Pasal 17."""

    pkp_min: Decimal
    pkp_max: Decimal | None
    tarif_persen: Decimal


# ======================================================================
# Pembulatan & konversi
# ======================================================================
def quantize_money(value: Decimal) -> Decimal:
    """Bulatkan nominal ke 2 desimal (ROUND_HALF_UP)."""
    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def floor_rupiah(value: Decimal) -> Decimal:
    """Floor ke rupiah penuh (dipakai PPh 21 TER)."""
    return value.to_integral_value(rounding=ROUND_FLOOR)


def floor_ribuan(value: Decimal) -> Decimal:
    """Floor ke ribuan penuh (dipakai PKP)."""
    return (value / THOUSAND).to_integral_value(rounding=ROUND_FLOOR) * THOUSAND


def percent_of(value: Decimal, percent: Decimal) -> Decimal:
    """Hitung `value × percent / 100`."""
    return value * percent / HUNDRED


# ======================================================================
# PTKP
# ======================================================================
def normalize_dependents(jumlah_tanggungan: int | None) -> int:
    """Batasi jumlah tanggungan 0–3."""
    if jumlah_tanggungan is None:
        return 0

    return max(0, min(MAX_DEPENDENTS, int(jumlah_tanggungan)))


def ptkp_annual(status_kawin: str | None, jumlah_tanggungan: int | None = None) -> Decimal:
    """PTKP tahunan berdasarkan status kawin & jumlah tanggungan."""
    status = (status_kawin or "TK").strip().upper()
    dependents = normalize_dependents(jumlah_tanggungan)
    base = PTKP_BASE_K if status == "K" else PTKP_BASE_TK

    return base + PTKP_PER_DEPENDENT * dependents


def ter_category(status_kawin: str | None, jumlah_tanggungan: int | None = None) -> str:
    """Kategori TER (A/B/C) dari status PTKP.

    Pemetaan PP 58/2023:
        A = TK/0, TK/1, K/0
        B = TK/2, TK/3, K/1, K/2
        C = K/3
    """
    status = (status_kawin or "TK").strip().upper()
    dependents = normalize_dependents(jumlah_tanggungan)

    if status == "K":
        if dependents == 0:
            return "A"
        if dependents <= 2:
            return "B"

        return "C"

    return "A" if dependents <= 1 else "B"


# ======================================================================
# TER (PP 58/2023)
# ======================================================================
def find_ter_rate(bruto: Decimal, brackets: Sequence[TerBracket]) -> Decimal:
    """Cari persentase TER untuk penghasilan bruto bulanan.

    Aturan lapisan: `bruto_min < bruto <= bruto_max`; lapisan pertama
    `0 <= bruto <= bruto_max`; lapisan terakhir `bruto > bruto_min`.

    Raises:
        ValueError: bila daftar bracket kosong.
    """
    if not brackets:
        raise ValueError("Bracket TER kosong — dataset PP 58/2023 belum di-seed.")

    if bruto <= ZERO:
        return brackets[0].tarif_persen

    for bracket in brackets:
        if bracket.bruto_max is None:
            if bruto > bracket.bruto_min:
                return bracket.tarif_persen

            continue

        if bruto <= bracket.bruto_max and (
            bruto > bracket.bruto_min or bracket.bruto_min == ZERO
        ):
            # Lapisan pertama (bruto_min = 0) selalu memenuhi bruto > min.
            return bracket.tarif_persen

    # Di luar jangkauan (seharusnya tidak terjadi bila data benar).
    return brackets[-1].tarif_persen


# ======================================================================
# Pasal 17 UU HPP (progresif)
# ======================================================================
def calc_pph17(pkp: Decimal, brackets: Sequence[Pph17Bracket]) -> Decimal:
    """Hitung PPh 21 setahun dengan tarif progresif Pasal 17."""
    if pkp <= ZERO:
        return ZERO

    if not brackets:
        raise ValueError("Bracket Pasal 17 kosong — dataset UU HPP belum di-seed.")

    total = ZERO

    for bracket in brackets:
        lower = bracket.pkp_min

        if pkp <= lower:
            break

        upper = bracket.pkp_max if bracket.pkp_max is not None else pkp
        taxable = min(pkp, upper) - lower

        if taxable > ZERO:
            total += percent_of(taxable, bracket.tarif_persen)

    return quantize_money(total)


def build_ter_brackets(
    rows: Sequence[dict[str, object]],
) -> tuple[TerBracket, ...]:
    """Konversi baris dataset (dict) menjadi `TerBracket`."""
    return tuple(
        TerBracket(
            bruto_min=Decimal(str(row["bruto_min"])),
            bruto_max=None if row.get("bruto_max") is None else Decimal(str(row["bruto_max"])),
            tarif_persen=Decimal(str(row["tarif_persen"])),
        )
        for row in rows
    )


def build_pph17_brackets(
    rows: Sequence[dict[str, object]],
) -> tuple[Pph17Bracket, ...]:
    """Konversi baris dataset (dict) menjadi `Pph17Bracket`."""
    return tuple(
        Pph17Bracket(
            pkp_min=Decimal(str(row["pkp_min"])),
            pkp_max=None if row.get("pkp_max") is None else Decimal(str(row["pkp_max"])),
            tarif_persen=Decimal(str(row["tarif_persen"])),
        )
        for row in rows
    )
