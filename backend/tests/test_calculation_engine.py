"""Test Calculation Engine TPP (`prd.md` §5.4) — presisi Decimal."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.services.calculation_engine import (
    AnnualReconciliation,
    CalculationInput,
    EmployeeContext,
    PeriodParameters,
    PtkpProfile,
    SalaryComponents,
    TppComponents,
    calculate,
    calculate_regular,
    calculate_thr_13,
)
from app.services.tax_engine import Pph17Bracket, TerBracket

TER_TEST = (
    TerBracket(Decimal("0"), Decimal("5000000"), Decimal("0")),
    TerBracket(Decimal("5000000"), Decimal("10000000"), Decimal("5")),
    TerBracket(Decimal("10000000"), None, Decimal("10")),
)

PPH17_TEST = (
    Pph17Bracket(Decimal("0"), Decimal("60000000"), Decimal("5")),
    Pph17Bracket(Decimal("60000000"), Decimal("250000000"), Decimal("15")),
    Pph17Bracket(Decimal("250000000"), Decimal("500000000"), Decimal("25")),
    Pph17Bracket(Decimal("500000000"), Decimal("5000000000"), Decimal("30")),
    Pph17Bracket(Decimal("5000000000"), None, Decimal("35")),
)

PAGU_10M = TppComponents(
    beban_kerja=Decimal("4000000"),
    prestasi_kerja=Decimal("3000000"),
    kondisi_kerja=Decimal("2000000"),
    kelangkaan_profesi=Decimal("1000000"),
)


def make_input(
    *,
    periode: str = "2026-07",
    employee: EmployeeContext | None = None,
    salary: SalaryComponents | None = None,
    parameters: PeriodParameters | None = None,
    tariff: TppComponents = PAGU_10M,
    additional: TppComponents | None = None,
    ptkp: PtkpProfile | None = None,
    annual: AnnualReconciliation | None = None,
    is_final_period: bool = False,
) -> CalculationInput:
    return CalculationInput(
        periode=periode,
        employee=employee
        or EmployeeContext(
            nip="198501012010011001",
            jenis_asn="PNS",
            golongan="III/a",
            nilai_kinerja=5,
        ),
        salary=salary or SalaryComponents(),
        parameters=parameters or PeriodParameters(),
        tariff=tariff,
        additional=additional or TppComponents(),
        ptkp=ptkp or PtkpProfile("TK", 0),
        ter_brackets=TER_TEST,
        pph17_brackets=PPH17_TEST,
        annual=annual,
        is_final_period=is_final_period,
    )


# ======================================================================
# A/B. Pagu & potongan dasar
# ======================================================================
class TestPaguDanPotonganDasar:
    def test_potongan_penuh(self) -> None:
        result = calculate_regular(make_input())

        assert result.tpp_bruto_awal == Decimal("10000000.00")
        assert result.prk_persen == Decimal("70.00")
        assert result.dk_persen == Decimal("30.00")
        assert result.total_tpp_diperhitungkan == Decimal("10000000.00")

    def test_nilai_kinerja_3(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=3)
        result = calculate_regular(make_input(employee=employee))

        assert result.prk_persen == Decimal("60.00")
        assert result.total_tpp_diperhitungkan == Decimal("9000000.00")

    def test_tanpa_nilai_kinerja_tanpa_pengecualian(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=None)
        result = calculate_regular(make_input(employee=employee))

        assert result.prk_persen == Decimal("20.00")
        assert result.total_tpp_diperhitungkan == Decimal("5000000.00")

    def test_dikecualikan_tidak_kena_potongan_50(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=None, excluded_from_performance=True)
        result = calculate_regular(make_input(employee=employee))

        assert result.prk_persen == Decimal("70.00")

    def test_tidak_menilai_kinerja_bawahan(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, not_assessing_subordinate=True)
        result = calculate_regular(make_input(employee=employee))

        assert result.prk_persen == Decimal("45.00")
        assert result.total_tpp_diperhitungkan == Decimal("7500000.00")

    @pytest.mark.parametrize(
        ("tingkat", "expected_dk", "expected_total"),
        [
            (1, "5.00", "7500000.00"),
            (2, "5.00", "7500000.00"),
            (3, "0.00", "7000000.00"),
        ],
    )
    def test_hukuman_disiplin(
        self,
        tingkat: int,
        expected_dk: str,
        expected_total: str,
    ) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, tingkat_hukuman=tingkat)
        result = calculate_regular(make_input(employee=employee))

        assert result.dk_persen == Decimal(expected_dk)
        assert result.total_tpp_diperhitungkan == Decimal(expected_total)

    def test_kehadiran_40_persen(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, persentase_kehadiran=Decimal("40"))
        result = calculate_regular(make_input(employee=employee))

        assert result.prk_persen == Decimal("70.00")
        assert result.dk_persen == Decimal("20.00")
        assert result.total_tpp_diperhitungkan == Decimal("9000000.00")

    def test_kehadiran_30_persen(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, persentase_kehadiran=Decimal("30"))
        result = calculate_regular(make_input(employee=employee))

        assert result.dk_persen == Decimal("10.00")
        assert result.total_tpp_diperhitungkan == Decimal("8000000.00")

    def test_kehadiran_50_persen_tidak_kena_potongan(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, persentase_kehadiran=Decimal("50"))
        result = calculate_regular(make_input(employee=employee))

        assert result.dk_persen == Decimal("30.00")

    def test_kehadiran_dihitung_dari_hari_kerja(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, hari_kerja=20, hari_hadir=6)
        result = calculate_regular(make_input(employee=employee))

        assert result.dk_persen == Decimal("10.00")  # 30% → potongan 20%

    def test_nrb_aktif(self) -> None:
        parameters = PeriodParameters(is_nrb_active=True)
        employee = EmployeeContext(nip="1", nilai_kinerja=5, nilai_nrb=Decimal("25"))
        result = calculate_regular(make_input(employee=employee, parameters=parameters))

        assert result.prk_persen == Decimal("55.00")
        assert result.total_tpp_diperhitungkan == Decimal("8500000.00")

    def test_fungsional_80_persen(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=5, is_fungsional_80=True)
        result = calculate_regular(make_input(employee=employee))

        assert result.tpp_bruto_awal == Decimal("8000000.00")

    def test_pppk_tidak_kena_80_ganda(self) -> None:
        employee = EmployeeContext(
            nip="1",
            jenis_asn="PPPK",
            nilai_kinerja=5,
            is_cpns_pppk_80=True,
        )
        result = calculate_regular(make_input(employee=employee))

        assert result.tpp_bruto_awal == Decimal("10000000.00")

    def test_cuti_sakit_potong_parameter(self) -> None:
        parameters = PeriodParameters(cuti_sakit_pct=Decimal("50"))
        employee = EmployeeContext(nip="1", nilai_kinerja=5, jenis_cuti="CS")
        result = calculate_regular(make_input(employee=employee, parameters=parameters))

        assert result.tpp_bruto_awal == Decimal("5000000.00")

    def test_selisih_jasa_pelayanan_blud(self) -> None:
        employee = EmployeeContext(
            nip="1",
            nilai_kinerja=5,
            golongan="III/a",
            jasa_pelayanan=Decimal("2000000"),
        )
        result = calculate_regular(make_input(employee=employee))

        assert result.tpp_bruto_awal == Decimal("8000000.00")
        assert result.pph21_final_jaspel == Decimal("100000.00")


# ======================================================================
# C. PPh 21
# ======================================================================
class TestPph21:
    def test_ter_bulanan(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"))
        result = calculate_regular(make_input(salary=salary))

        # bruto pajak 15 jt → TER 10% = 1,5 jt
        assert result.pph21_tpp == Decimal("1500000.00")

    def test_pph21_gaji_mengurangi(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"), pph21_gaji=Decimal("300000"))
        result = calculate_regular(make_input(salary=salary))

        assert result.pph21_tpp == Decimal("1200000.00")

    def test_ter_floor_rupiah(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5555555"))
        result = calculate_regular(make_input(salary=salary, tariff=TppComponents.zeros()))

        # 5.555.555 × 5% = 277.777,75 → floor 277.777
        assert result.pph21_tpp == Decimal("277777")

    def test_pasal_17_kelebihan_bayar(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"))
        annual = AnnualReconciliation(
            bruto_setahun=Decimal("50000000"),
            pph21_gaji_setahun=Decimal("2000000"),
        )
        result = calculate_regular(make_input(salary=salary, annual=annual, is_final_period=True))

        assert result.pph21_kelebihan_bayar == Decimal("1450000.00")
        assert result.pph21_tpp == Decimal("0.00")

    def test_pasal_17_normal(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"))
        annual = AnnualReconciliation(bruto_setahun=Decimal("100000000"))
        result = calculate_regular(make_input(salary=salary, annual=annual, is_final_period=True))

        # bruto setahun 115 jt − PTKP 54 jt = 61 jt → 3,15 jt
        assert result.pph21_tpp == Decimal("3150000.00")
        assert result.pph21_kelebihan_bayar == Decimal("0.00")

    @pytest.mark.parametrize(
        ("golongan", "expected"),
        [
            ("I/a", "0"),
            ("II/b", "0"),
            ("III/a", "100000.00"),
            ("IV/b", "300000.00"),
        ],
    )
    def test_pph_final_jasa_pelayanan(self, golongan: str, expected: str) -> None:
        employee = EmployeeContext(
            nip="1",
            nilai_kinerja=5,
            golongan=golongan,
            jasa_pelayanan=Decimal("2000000"),
        )
        result = calculate_regular(make_input(employee=employee))

        assert result.pph21_final_jaspel == Decimal(expected)


# ======================================================================
# D. BPJS Kesehatan
# ======================================================================
class TestBpjs:
    def test_plafon_batas_atas(self) -> None:
        salary = SalaryComponents(gaji_pokok=Decimal("6000000"))
        result = calculate_regular(make_input(salary=salary))

        # bruto BPJS 16 jt → dibatasi 12 jt → PPU 120 rb, APBD 480 rb
        assert result.bpjs_ppu_1pct == Decimal("120000.00")
        assert result.bpjs_apbd_4pct == Decimal("480000.00")

    def test_pengurangan_basis_gaji(self) -> None:
        salary = SalaryComponents(gaji_pokok=Decimal("6000000"), bpjs_ppu_gaji=Decimal("100000"))
        result = calculate_regular(make_input(salary=salary))

        # dasar 12 jt − basis gaji 10 jt = 2 jt → PPU 20 rb, APBD 80 rb
        assert result.bpjs_ppu_1pct == Decimal("20000.00")
        assert result.bpjs_apbd_4pct == Decimal("80000.00")

    def test_bebas_bpjs(self) -> None:
        result = calculate_regular(make_input(parameters=PeriodParameters(is_bpjs_exempt=True)))

        assert result.bpjs_ppu_1pct == Decimal("0")
        assert result.bpjs_apbd_4pct == Decimal("0")


# ======================================================================
# E. TPP Diterima
# ======================================================================
class TestTppDiterima:
    def test_reguler(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"))
        result = calculate_regular(make_input(salary=salary))

        # 10 jt − 1,5 jt − 100 rb
        assert result.tpp_diterima == Decimal("8400000.00")

    def test_dtp_tidak_memotong(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"))
        result = calculate_regular(
            make_input(salary=salary, parameters=PeriodParameters(is_pph_dtp=True)),
        )

        assert result.pph21_tpp == Decimal("1500000.00")
        assert result.tpp_diterima == Decimal("9900000.00")


# ======================================================================
# F. Periode 13 (TPP THR) & 14 (TPP 13)
# ======================================================================
class TestThr13:
    def test_pppk_proporsional_n_12(self) -> None:
        employee = EmployeeContext(nip="1", jenis_asn="PPPK", masa_kerja_bulan=6)
        result = calculate_thr_13(make_input(periode="2026-13", employee=employee))

        assert result.total_tpp_diperhitungkan == Decimal("5000000.00")
        assert result.bpjs_ppu_1pct == Decimal("0")
        assert result.tpp_diterima == Decimal("5000000.00")

    def test_pppk_kurang_sebulan_nol(self) -> None:
        employee = EmployeeContext(nip="1", jenis_asn="PPPK", masa_kerja_bulan=0)
        result = calculate_thr_13(make_input(periode="2026-13", employee=employee))

        assert result.total_tpp_diperhitungkan == Decimal("0")

    def test_cltn_dikecualikan(self) -> None:
        employee = EmployeeContext(nip="1", jenis_cuti="CLTN")
        result = calculate_thr_13(make_input(periode="2026-14", employee=employee))

        assert result.total_tpp_diperhitungkan == Decimal("0")
        assert result.snapshot["mode"] == "EXCLUDED"

    def test_kebijakan_persentase(self) -> None:
        parameters = PeriodParameters(thr_13_policy_pct=Decimal("50"))
        result = calculate_thr_13(make_input(periode="2026-13", parameters=parameters))

        assert result.total_tpp_diperhitungkan == Decimal("5000000.00")

    def test_pph_dtp_dilaporkan_tanpa_potong(self) -> None:
        salary = SalaryComponents(gaji_bruto=Decimal("5000000"))
        result = calculate_thr_13(make_input(periode="2026-13", salary=salary))

        assert result.pph21_tpp == Decimal("1500000.00")
        assert result.tpp_diterima == Decimal("10000000.00")

    def test_dispatch_periode(self) -> None:
        result_reguler = calculate(make_input(periode="2026-12"))
        result_thr = calculate(make_input(periode="2026-13"))

        assert result_reguler.snapshot["mode"] == "REGULER"
        assert result_thr.snapshot["mode"] == "THR_GAJI_13"


# ======================================================================
# Presisi & snapshot
# ======================================================================
class TestPresisiDanSnapshot:
    def test_tidak_ada_float_artifact(self) -> None:
        tariff = TppComponents(beban_kerja=Decimal("3333333.33"))
        result = calculate_regular(make_input(tariff=tariff))

        assert isinstance(result.total_tpp_diperhitungkan, Decimal)
        assert result.total_tpp_diperhitungkan == Decimal("3333333.33")

    def test_pembulatan_dua_desimal(self) -> None:
        employee = EmployeeContext(nip="1", nilai_kinerja=3)
        result = calculate_regular(make_input(employee=employee))

        assert result.total_tpp_diperhitungkan == Decimal("9000000.00")

    def test_snapshot_terisi(self) -> None:
        result = calculate_regular(make_input())

        assert result.snapshot["mode"] == "REGULER"
        assert result.snapshot["nip"] == "198501012010011001"
        assert "beban_kerja" in result.snapshot["pagu_kriteria"]
        assert result.snapshot["pph21"]["mode"] == "TER_BULANAN"
