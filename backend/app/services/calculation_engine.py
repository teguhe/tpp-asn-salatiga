"""Calculation Engine TPP — presisi `Decimal` (tanpa `float`).

Mengimplementasikan `prd.md` §5.4:
A. Pagu TPP 4 kriteria (+ TPP Tambahan, 80%, Cuti Sakit, selisih Jasa Pelayanan)
B. KPT-PRK (maks 70%) & KPT-DK (maks 30%, termasuk potongan kehadiran < 50%)
C. PPh 21 (TER bulanan, rekonsiliasi Pasal 17 akhir periode, PPh Final Jaspel)
D. BPJS Kesehatan (1% PPU & 4% APBD dengan plafon)
E. TPP Diterima (netto transfer)
F. Aturan khusus periode 13 (TPP THR) & 14 (TPP 13)

Modul ini **murni fungsi** (tanpa akses database) sehingga mudah diuji
dan dipanggil dari service pengajuan (Phase 4.6).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.services.tax_engine import (
    ZERO,
    Pph17Bracket,
    TerBracket,
    calc_pph17,
    find_ter_rate,
    floor_ribuan,
    floor_rupiah,
    percent_of,
    ptkp_annual,
    quantize_money,
    ter_category,
)

HUNDRED = Decimal("100")
ONE = Decimal("1")

# Batas maksimal komponen pengurang.
MAX_PRK_PERSEN = Decimal("70")
MAX_DK_PERSEN = Decimal("30")

# Potongan nilai kinerja terhadap PRK.
PERFORMANCE_DEDUCTION: dict[int, Decimal] = {
    5: ZERO,
    4: ZERO,
    3: Decimal("10"),
    2: Decimal("15"),
    1: Decimal("20"),
}
NO_PERFORMANCE_DEDUCTION = Decimal("50")
NOT_ASSESSING_SUBORDINATE_DEDUCTION = Decimal("25")

# Tarif PPh Final Jasa Pelayanan berdasarkan golongan.
PPH_FINAL_GOL_III = Decimal("5")
PPH_FINAL_GOL_IV = Decimal("15")

CRITERIA_FIELDS: tuple[str, ...] = (
    "beban_kerja",
    "prestasi_kerja",
    "kondisi_kerja",
    "kelangkaan_profesi",
)


# ======================================================================
# Value objects
# ======================================================================
@dataclass(frozen=True, slots=True)
class TppComponents:
    """Empat komponen TPP (reguler maupun tambahan)."""

    beban_kerja: Decimal = ZERO
    prestasi_kerja: Decimal = ZERO
    kondisi_kerja: Decimal = ZERO
    kelangkaan_profesi: Decimal = ZERO

    @classmethod
    def zeros(cls) -> TppComponents:
        return cls()

    def total(self) -> Decimal:
        return (
            self.beban_kerja
            + self.prestasi_kerja
            + self.kondisi_kerja
            + self.kelangkaan_profesi
        )

    def __add__(self, other: TppComponents) -> TppComponents:
        return TppComponents(
            *(getattr(self, field) + getattr(other, field) for field in CRITERIA_FIELDS),
        )

    def scaled(self, factor: Decimal) -> TppComponents:
        return TppComponents(*(getattr(self, field) * factor for field in CRITERIA_FIELDS))

    def quantized(self) -> TppComponents:
        return TppComponents(*(quantize_money(getattr(self, field)) for field in CRITERIA_FIELDS))

    def as_dict(self) -> dict[str, str]:
        return {field: str(getattr(self, field)) for field in CRITERIA_FIELDS}


@dataclass(frozen=True, slots=True)
class AttendanceTier:
    """Tier potongan kehadiran < 50% (hanya memotong DK)."""

    max_pct: Decimal
    deduction_pct: Decimal


@dataclass(frozen=True, slots=True)
class PeriodParameters:
    """Parameter perhitungan aktif untuk satu periode."""

    tl1: Decimal = Decimal("0.50")
    tl2: Decimal = Decimal("1.25")
    tl3: Decimal = Decimal("1.50")
    tl4: Decimal = Decimal("2.00")
    psw1: Decimal = Decimal("0.50")
    psw2: Decimal = Decimal("1.25")
    psw3: Decimal = Decimal("1.50")
    psw4: Decimal = Decimal("2.00")
    tmk: Decimal = Decimal("3.00")
    hukdis_ringan: Decimal = Decimal("25.00")
    hukdis_sedang: Decimal = Decimal("25.00")
    hukdis_berat: Decimal = Decimal("50.00")
    cuti_sakit_pct: Decimal = ZERO
    nrb_pct: Decimal = ZERO
    is_nrb_active: bool = False
    bpjs_max_cap: Decimal = Decimal("12000000.00")
    attendance_below_50_enabled: bool = True
    attendance_tiers: tuple[AttendanceTier, ...] = (
        AttendanceTier(max_pct=Decimal("40"), deduction_pct=Decimal("10.00")),
        AttendanceTier(max_pct=Decimal("30"), deduction_pct=Decimal("20.00")),
    )
    thr_13_policy_pct: Decimal = Decimal("100.00")
    is_pph_dtp: bool = False
    is_bpjs_exempt: bool = False

    @classmethod
    def from_model(cls, model: Any) -> PeriodParameters:
        """Bangun parameter dari model `CalculationParameter`."""
        raw_tiers = getattr(model, "attendance_below_50_tiers", None) or []
        tiers = tuple(
            AttendanceTier(
                max_pct=Decimal(str(tier.get("max_pct", 0))),
                deduction_pct=Decimal(str(tier.get("deduction_pct", 0))),
            )
            for tier in raw_tiers
            if isinstance(tier, dict)
        )

        return cls(
            tl1=model.tl1,
            tl2=model.tl2,
            tl3=model.tl3,
            tl4=model.tl4,
            psw1=model.psw1,
            psw2=model.psw2,
            psw3=model.psw3,
            psw4=model.psw4,
            tmk=model.tmk,
            hukdis_ringan=model.hukdis_ringan,
            hukdis_sedang=model.hukdis_sedang,
            hukdis_berat=model.hukdis_berat,
            cuti_sakit_pct=model.cuti_sakit_pct,
            nrb_pct=model.nrb_pct,
            is_nrb_active=model.is_nrb_active,
            bpjs_max_cap=model.bpjs_max_cap,
            attendance_below_50_enabled=model.attendance_below_50_enabled,
            attendance_tiers=tiers or cls().attendance_tiers,
            thr_13_policy_pct=model.thr_13_policy_pct,
            is_pph_dtp=model.is_pph_dtp,
            is_bpjs_exempt=model.is_bpjs_exempt,
        )


@dataclass(frozen=True, slots=True)
class SalaryComponents:
    """Komponen gaji ASN per periode."""

    gaji_pokok: Decimal = ZERO
    tj_istri: Decimal = ZERO
    tj_anak: Decimal = ZERO
    tj_struktural: Decimal = ZERO
    tj_fungsional: Decimal = ZERO
    tj_pelaksana: Decimal = ZERO
    gaji_bruto: Decimal = ZERO
    biaya_jabatan: Decimal = ZERO
    iuran_pensiun: Decimal = ZERO
    pph21_gaji: Decimal = ZERO
    bpjs_ppu_gaji: Decimal = ZERO

    @property
    def komponen_gaji(self) -> Decimal:
        """Jumlah komponen gaji dasar (untuk bruto BPJS)."""
        return (
            self.gaji_pokok
            + self.tj_istri
            + self.tj_anak
            + self.tj_struktural
            + self.tj_fungsional
            + self.tj_pelaksana
        )

    @classmethod
    def from_model(cls, model: Any) -> SalaryComponents:
        """Bangun dari model `MasterSalary`."""
        if model is None:
            return cls()

        return cls(
            gaji_pokok=model.gaji_pokok,
            tj_istri=model.tj_istri,
            tj_anak=model.tj_anak,
            tj_struktural=model.tj_struktural,
            tj_fungsional=model.tj_fungsional,
            tj_pelaksana=model.tj_pelaksana,
            gaji_bruto=model.gaji_bruto,
            biaya_jabatan=model.biaya_jabatan,
            iuran_pensiun=model.iuran_pensiun,
            pph21_gaji=model.pph21_gaji,
            bpjs_ppu_gaji=model.bpjs_ppu_gaji,
        )


@dataclass(frozen=True, slots=True)
class EmployeeContext:
    """Seluruh input per-pegawai yang relevan untuk kalkulasi."""

    nip: str
    nama: str = ""
    jenis_asn: str = "PNS"
    golongan: str | None = None
    unit_id: str | None = None

    # Kinerja & pengurang PRK.
    nilai_kinerja: int | None = None
    excluded_from_performance: bool = False
    not_assessing_subordinate: bool = False
    nilai_nrb: Decimal | None = None

    # Pengurang DK (jumlah kejadian).
    tl1: int = 0
    tl2: int = 0
    tl3: int = 0
    tl4: int = 0
    psw1: int = 0
    psw2: int = 0
    psw3: int = 0
    psw4: int = 0
    tmk: int = 0

    # Kehadiran & cuti.
    hari_kerja: int = 0
    hari_hadir: int = 0
    persentase_kehadiran: Decimal | None = None
    jenis_cuti: str | None = None
    tingkat_hukuman: int | None = None

    # Komponen lain.
    jasa_pelayanan: Decimal = ZERO
    zakat: Decimal = ZERO

    # Penyesuaian tarif.
    is_fungsional_80: bool = False
    is_cpns_pppk_80: bool = False

    # Khusus periode 13/14.
    is_thr_excluded: bool = False
    masa_kerja_bulan: int | None = None


@dataclass(frozen=True, slots=True)
class PtkpProfile:
    """Profil PTKP tahunan pegawai."""

    status_kawin: str = "TK"
    jumlah_tanggungan: int = 0

    @property
    def annual(self) -> Decimal:
        return ptkp_annual(self.status_kawin, self.jumlah_tanggungan)

    @property
    def category(self) -> str:
        return ter_category(self.status_kawin, self.jumlah_tanggungan)


@dataclass(frozen=True, slots=True)
class AnnualReconciliation:
    """Agregat tahun berjalan untuk rekonsiliasi akhir periode (Pasal 17)."""

    bruto_setahun: Decimal = ZERO
    pengurang_setahun: Decimal = ZERO
    pph21_gaji_setahun: Decimal = ZERO
    total_ter_tpp_sebelumnya: Decimal = ZERO


@dataclass(frozen=True, slots=True)
class CalculationInput:
    """Input lengkap satu baris perhitungan."""

    periode: str
    employee: EmployeeContext
    salary: SalaryComponents
    parameters: PeriodParameters
    tariff: TppComponents
    additional: TppComponents = TppComponents()
    ptkp: PtkpProfile = PtkpProfile()
    ter_brackets: Sequence[TerBracket] = ()
    pph17_brackets: Sequence[Pph17Bracket] = ()
    annual: AnnualReconciliation | None = None
    is_final_period: bool = False
    is_pph_dtp: bool = False


@dataclass(frozen=True, slots=True)
class CalculationResult:
    """Hasil perhitungan satu baris (siap disimpan ke `pengajuan_detail`)."""

    tpp_bruto_awal: Decimal
    prk_persen: Decimal
    dk_persen: Decimal
    tpp_diperhitungkan: TppComponents
    total_tpp_diperhitungkan: Decimal
    pph21_tpp: Decimal
    pph21_final_jaspel: Decimal
    pph21_kelebihan_bayar: Decimal
    bpjs_ppu_1pct: Decimal
    bpjs_apbd_4pct: Decimal
    tpp_diterima: Decimal
    ter_rate: Decimal
    snapshot: dict[str, Any]


# ======================================================================
# Helper internal
# ======================================================================
def _attendance_percentage(employee: EmployeeContext) -> Decimal | None:
    """Persentase kehadiran (eksplisit atau dari hari hadir/hari kerja)."""
    if employee.persentase_kehadiran is not None:
        return employee.persentase_kehadiran

    if employee.hari_kerja > 0:
        return Decimal(employee.hari_hadir) / Decimal(employee.hari_kerja) * HUNDRED

    return None


def _attendance_deduction(
    percentage: Decimal | None,
    parameters: PeriodParameters,
) -> Decimal:
    """Potongan kehadiran < 50% (hanya memotong komponen DK)."""
    if (
        not parameters.attendance_below_50_enabled
        or percentage is None
        or percentage >= Decimal("50")
    ):
        return ZERO

    for tier in sorted(parameters.attendance_tiers, key=lambda item: item.max_pct):
        if percentage <= tier.max_pct:
            return tier.deduction_pct

    return ZERO


def _nrb_deduction(employee: EmployeeContext, parameters: PeriodParameters) -> Decimal:
    """Potongan NRB (bila toggle aktif)."""
    if parameters.nrb_pct > ZERO:
        return parameters.nrb_pct

    nrb = employee.nilai_nrb

    if nrb is None:
        return ZERO

    if nrb < Decimal("30"):
        return Decimal("15.00")
    if nrb <= Decimal("50"):
        return Decimal("10.00")
    if nrb <= Decimal("60"):
        return Decimal("5.00")

    return ZERO


def _hukdis_deduction(tingkat: int | None, parameters: PeriodParameters) -> Decimal:
    """Potongan hukuman disiplin (1=Ringan, 2=Sedang, 3=Berat)."""
    mapping = {
        1: parameters.hukdis_ringan,
        2: parameters.hukdis_sedang,
        3: parameters.hukdis_berat,
    }

    return mapping.get(tingkat or 0, ZERO)


def _prk_deduction(employee: EmployeeContext, parameters: PeriodParameters) -> Decimal:
    """Total potongan KPT-PRK (maks 70%)."""
    total = ZERO

    if employee.nilai_kinerja is None:
        if not employee.excluded_from_performance:
            total += NO_PERFORMANCE_DEDUCTION
    else:
        total += PERFORMANCE_DEDUCTION.get(employee.nilai_kinerja, ZERO)

    if employee.not_assessing_subordinate:
        total += NOT_ASSESSING_SUBORDINATE_DEDUCTION

    if parameters.is_nrb_active:
        total += _nrb_deduction(employee, parameters)

    return total


def _dk_deduction(employee: EmployeeContext, parameters: PeriodParameters) -> Decimal:
    """Total potongan KPT-DK (maks 30%, termasuk kehadiran < 50%)."""
    total = (
        employee.tl1 * parameters.tl1
        + employee.tl2 * parameters.tl2
        + employee.tl3 * parameters.tl3
        + employee.tl4 * parameters.tl4
        + employee.psw1 * parameters.psw1
        + employee.psw2 * parameters.psw2
        + employee.psw3 * parameters.psw3
        + employee.psw4 * parameters.psw4
        + employee.tmk * parameters.tmk
    )
    total += _hukdis_deduction(employee.tingkat_hukuman, parameters)
    total += _attendance_deduction(_attendance_percentage(employee), parameters)

    return total


def _apply_pagu_adjustments(inp: CalculationInput) -> TppComponents:
    """Terapkan TPP Tambahan, 80%, Cuti Sakit, dan selisih Jasa Pelayanan."""
    employee = inp.employee
    parameters = inp.parameters
    pagu = inp.tariff + inp.additional

    # 80% khusus basis tarif PNS — tarif PPPK (Lampiran II) tidak dipotong ganda.
    if employee.is_fungsional_80 or (
        employee.is_cpns_pppk_80 and employee.jenis_asn.upper() != "PPPK"
    ):
        pagu = pagu.scaled(Decimal("0.80"))

    # Cuti sakit (CS) → potongan persentase parameter.
    if (employee.jenis_cuti or "").upper() == "CS" and parameters.cuti_sakit_pct > ZERO:
        pagu = pagu.scaled(ONE - parameters.cuti_sakit_pct / HUNDRED)

    # Selisih bayar Jasa Pelayanan BLUD (dialokasikan proporsional).
    total = pagu.total()
    jasa = employee.jasa_pelayanan

    if jasa > ZERO and total > ZERO:
        selisih = max(ZERO, total - jasa)

        if selisih < total:
            pagu = pagu.scaled(selisih / total)

    return pagu.quantized()


def _pph_final_jaspel_rate(golongan: str | None) -> Decimal:
    """Tarif PPh Final Jasa Pelayanan: Gol III 5%, Gol IV 15%, lainnya 0%."""
    normalized = (golongan or "").strip().upper()

    if normalized.startswith("IV"):
        return PPH_FINAL_GOL_IV
    if normalized.startswith("III"):
        return PPH_FINAL_GOL_III

    return ZERO


def _pph21_monthly(bruto_pajak: Decimal, ter_rate: Decimal, pph21_gaji: Decimal) -> Decimal:
    """PPh 21 TER bulanan: `max(0, floor(bruto × %TER) - PPh21_Gaji)`."""
    ter_total = floor_rupiah(percent_of(bruto_pajak, ter_rate))

    return max(ZERO, quantize_money(ter_total - pph21_gaji))


def _calc_bpjs(
    inp: CalculationInput,
    total_diperhitungkan: Decimal,
) -> tuple[Decimal, Decimal]:
    """BPJS Kesehatan 1% PPU & 4% APBD dengan plafon batas atas."""
    if inp.parameters.is_bpjs_exempt:
        return ZERO, ZERO

    salary = inp.salary
    bruto_bpjs = quantize_money(
        salary.komponen_gaji + total_diperhitungkan + inp.employee.jasa_pelayanan,
    )
    dasar_bpjs = min(bruto_bpjs, inp.parameters.bpjs_max_cap)
    basis_gaji = salary.bpjs_ppu_gaji * HUNDRED
    netto_dasar = max(ZERO, dasar_bpjs - basis_gaji)

    return (
        quantize_money(percent_of(netto_dasar, Decimal("1"))),
        quantize_money(percent_of(netto_dasar, Decimal("4"))),
    )


def _reconcile_final_period(
    inp: CalculationInput,
    bruto_pajak: Decimal,
) -> tuple[Decimal, Decimal, dict[str, Any]]:
    """Rekonsiliasi akhir periode (Pasal 17) + deteksi kelebihan bayar."""
    annual = inp.annual or AnnualReconciliation()
    salary = inp.salary

    bruto_setahun = annual.bruto_setahun + bruto_pajak
    pengurang_setahun = (
        annual.pengurang_setahun
        + salary.biaya_jabatan
        + salary.iuran_pensiun
        + inp.employee.zakat
    )
    netto_setahun = bruto_setahun - pengurang_setahun
    pkp = floor_ribuan(max(ZERO, netto_setahun - inp.ptkp.annual))
    pph_setahun = calc_pph17(pkp, inp.pph17_brackets)
    pph_akhir = quantize_money(
        pph_setahun - annual.pph21_gaji_setahun - annual.total_ter_tpp_sebelumnya,
    )

    detail = {
        "bruto_setahun": str(quantize_money(bruto_setahun)),
        "pengurang_setahun": str(quantize_money(pengurang_setahun)),
        "netto_setahun": str(quantize_money(netto_setahun)),
        "ptkp_tahunan": str(inp.ptkp.annual),
        "pkp": str(pkp),
        "pph21_setahun": str(pph_setahun),
        "pph21_gaji_setahun": str(annual.pph21_gaji_setahun),
        "total_ter_tpp_sebelumnya": str(annual.total_ter_tpp_sebelumnya),
        "pph21_akhir": str(pph_akhir),
    }

    if pph_akhir < ZERO:
        return ZERO, quantize_money(-pph_akhir), detail

    return max(ZERO, pph_akhir), ZERO, detail


def _empty_result(inp: CalculationInput, *, reason: str) -> CalculationResult:
    """Hasil nol (mis. ASN dikecualikan pada periode 13/14)."""
    ter_rate = ZERO

    if inp.ter_brackets:
        ter_rate = find_ter_rate(inp.salary.gaji_bruto, inp.ter_brackets)

    return CalculationResult(
        tpp_bruto_awal=ZERO,
        prk_persen=ZERO,
        dk_persen=ZERO,
        tpp_diperhitungkan=TppComponents.zeros(),
        total_tpp_diperhitungkan=ZERO,
        pph21_tpp=ZERO,
        pph21_final_jaspel=ZERO,
        pph21_kelebihan_bayar=ZERO,
        bpjs_ppu_1pct=ZERO,
        bpjs_apbd_4pct=ZERO,
        tpp_diterima=ZERO,
        ter_rate=ter_rate,
        snapshot={"mode": "EXCLUDED", "reason": reason},
    )


# ======================================================================
# Entry point
# ======================================================================
def calculate(inp: CalculationInput) -> CalculationResult:
    """Dispatch kalkulasi berdasarkan periode (13/14 = THR/TPP 13)."""
    try:
        month = int(inp.periode.split("-")[1])
    except (IndexError, ValueError):
        month = 0

    if month in {13, 14}:
        return calculate_thr_13(inp)

    return calculate_regular(inp)


def calculate_regular(inp: CalculationInput) -> CalculationResult:
    """Kalkulasi periode reguler (Jan–Des)."""
    employee = inp.employee
    parameters = inp.parameters

    pagu = _apply_pagu_adjustments(inp)
    tpp_bruto_awal = quantize_money(pagu.total())

    prk_deduction = _prk_deduction(employee, parameters)
    dk_deduction = _dk_deduction(employee, parameters)
    prk_persen = max(ZERO, MAX_PRK_PERSEN - prk_deduction)
    dk_persen = max(ZERO, MAX_DK_PERSEN - dk_deduction)
    persen_tpp = min(HUNDRED, prk_persen + dk_persen)

    tpp_diperhitungkan = pagu.scaled(persen_tpp / HUNDRED).quantized()
    total_diperhitungkan = quantize_money(tpp_diperhitungkan.total())

    # --- PPh 21 ---
    bruto_pajak = quantize_money(inp.salary.gaji_bruto + total_diperhitungkan)
    ter_rate = find_ter_rate(bruto_pajak, inp.ter_brackets)
    pph_detail: dict[str, Any] = {"mode": "TER_BULANAN", "bruto_pajak": str(bruto_pajak)}
    kelebihan_bayar = ZERO

    if inp.is_final_period:
        pph21_tpp, kelebihan_bayar, pph_detail = _reconcile_final_period(inp, bruto_pajak)
        pph_detail["mode"] = "PASAL_17_AKHIR_PERIODE"
        pph_detail["ter_rate"] = str(ter_rate)
    else:
        pph21_tpp = _pph21_monthly(bruto_pajak, ter_rate, inp.salary.pph21_gaji)
        pph_detail["pph21_ter_total"] = str(
            floor_rupiah(percent_of(bruto_pajak, ter_rate)),
        )
        pph_detail["pph21_gaji"] = str(inp.salary.pph21_gaji)

    pph_final_jaspel = quantize_money(
        percent_of(employee.jasa_pelayanan, _pph_final_jaspel_rate(employee.golongan)),
    )

    # --- BPJS Kesehatan ---
    bpjs_ppu, bpjs_apbd = _calc_bpjs(inp, total_diperhitungkan)

    # --- TPP Diterima ---
    is_dtp = inp.is_pph_dtp or parameters.is_pph_dtp

    if is_dtp:
        # PPh 21 DTP dilaporkan tetapi tidak memotong TPP diterima.
        tpp_diterima = quantize_money(total_diperhitungkan - bpjs_ppu)
    else:
        tpp_diterima = quantize_money(total_diperhitungkan - pph21_tpp - bpjs_ppu)

    snapshot: dict[str, Any] = {
        "mode": "REGULER",
        "periode": inp.periode,
        "nip": employee.nip,
        "pagu_kriteria": pagu.as_dict(),
        "pph21": pph_detail,
        "persen_tpp": str(persen_tpp),
        "is_pph_dtp": is_dtp,
    }

    return CalculationResult(
        tpp_bruto_awal=tpp_bruto_awal,
        prk_persen=quantize_money(prk_persen),
        dk_persen=quantize_money(dk_persen),
        tpp_diperhitungkan=tpp_diperhitungkan,
        total_tpp_diperhitungkan=total_diperhitungkan,
        pph21_tpp=pph21_tpp,
        pph21_final_jaspel=pph_final_jaspel,
        pph21_kelebihan_bayar=kelebihan_bayar,
        bpjs_ppu_1pct=bpjs_ppu,
        bpjs_apbd_4pct=bpjs_apbd,
        tpp_diterima=tpp_diterima,
        ter_rate=ter_rate,
        snapshot=snapshot,
    )


def calculate_thr_13(inp: CalculationInput) -> CalculationResult:
    """Kalkulasi periode 13 (TPP THR) & 14 (TPP Gaji ke-13) — PP 9/2026."""
    employee = inp.employee
    parameters = inp.parameters

    if employee.is_thr_excluded or (employee.jenis_cuti or "").upper() == "CLTN":
        return _empty_result(inp, reason="CLTN_ATAU_PENUGASAN_LUAR")

    pagu = _apply_pagu_adjustments(inp)
    factor = parameters.thr_13_policy_pct / HUNDRED

    # PPPK: proporsional masa kerja n/12; < 1 bulan = Rp0.
    if employee.jenis_asn.upper() == "PPPK" and employee.masa_kerja_bulan is not None:
        months = max(0, employee.masa_kerja_bulan)

        if months < 1:
            factor = ZERO
        elif months < 12:
            factor *= Decimal(months) / Decimal("12")

    if factor <= ZERO:
        return _empty_result(inp, reason="MASA_KERJA_NOL")

    tpp_diperhitungkan = pagu.scaled(factor).quantized()
    total_diperhitungkan = quantize_money(tpp_diperhitungkan.total())

    # PPh 21 DTP: dihitung untuk pelaporan, tidak memotong TPP diterima.
    bruto_pajak = quantize_money(inp.salary.gaji_bruto + total_diperhitungkan)
    ter_rate = find_ter_rate(bruto_pajak, inp.ter_brackets)
    pph21_dtp = _pph21_monthly(bruto_pajak, ter_rate, inp.salary.pph21_gaji)

    snapshot: dict[str, Any] = {
        "mode": "THR_GAJI_13" if inp.periode.endswith("13") else "TPP_13",
        "periode": inp.periode,
        "nip": employee.nip,
        "faktor_proporsional": str(factor),
        "berbasis": "Februari" if inp.periode.endswith("13") else "Mei",
        "pph21_dtp_dilaporkan": str(pph21_dtp),
        "bpjs": "EXEMPT",
    }

    return CalculationResult(
        tpp_bruto_awal=total_diperhitungkan,
        prk_persen=HUNDRED,
        dk_persen=ZERO,
        tpp_diperhitungkan=tpp_diperhitungkan,
        total_tpp_diperhitungkan=total_diperhitungkan,
        pph21_tpp=pph21_dtp,
        pph21_final_jaspel=ZERO,
        pph21_kelebihan_bayar=ZERO,
        bpjs_ppu_1pct=ZERO,
        bpjs_apbd_4pct=ZERO,
        # PPh 21 DTP tidak memotong TPP diterima.
        tpp_diterima=total_diperhitungkan,
        ter_rate=ter_rate,
        snapshot=snapshot,
    )
