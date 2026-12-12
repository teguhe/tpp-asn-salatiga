"""Test utilitas Dashboard Summary & Monitoring."""

from __future__ import annotations

from decimal import Decimal

from app.models.user import User
from app.schemas.dashboard import (
    DashboardContext,
    DashboardKpi,
    DashboardStats,
    MonitoringBpjsRow,
    MonitoringPph21Row,
    MonitoringTppRow,
    OpdProgressRow,
)
from app.services.dashboard_service import compute_percentage, scope_unit_for_actor
from fastapi.testclient import TestClient


class TestComputePercentage:
    def test_normal(self) -> None:
        assert compute_percentage(50, 100) == Decimal("50.00")

    def test_pembulatan(self) -> None:
        assert compute_percentage(1, 3) == Decimal("33.33")

    def test_total_nol(self) -> None:
        assert compute_percentage(10, 0) == Decimal("0")

    def test_part_nol(self) -> None:
        assert compute_percentage(0, 100) == Decimal("0.00")

    def test_decimal_input(self) -> None:
        assert compute_percentage(Decimal("2.5"), Decimal("10")) == Decimal("25.00")


class TestScopeUnit:
    def test_admin_opd_dipaksa_ke_unit_sendiri(self) -> None:
        actor = User(role="admin_opd", unit_id="DINKES", email="a@b.go.id", full_name="A")

        assert scope_unit_for_actor(actor, "SETDA") == "DINKES"
        assert scope_unit_for_actor(actor, None) == "DINKES"

    def test_role_global_mengikuti_permintaan(self) -> None:
        for role in ("super_admin", "admin_utama", "admin_kota", "audit"):
            actor = User(role=role, unit_id=None, email="a@b.go.id", full_name="A")

            assert scope_unit_for_actor(actor, "SETDA") == "SETDA"
            assert scope_unit_for_actor(actor, None) is None


class TestSchemas:
    def test_context(self) -> None:
        context = DashboardContext(
            user_email="admin@salatiga.go.id",
            user_name="Admin",
            role="admin_kota",
            unit_id=None,
            periode="2026-12",
            max_period="2027-12",
            maintenance_mode=False,
            ptkp_tahun=2026,
            ptkp_locked=True,
        )

        assert context.ptkp_locked is True

    def test_kpi_default(self) -> None:
        kpi = DashboardKpi(total_users=0, active_users=0, total_periods=0)

        assert kpi.users_by_role == {}
        assert kpi.first_period is None

    def test_stats_default_nol(self) -> None:
        stats = DashboardStats()

        assert stats.total_tpp_bruto == Decimal("0")
        assert stats.jumlah_pengajuan == 0

    def test_opd_progress_default(self) -> None:
        row = OpdProgressRow(unit_id="DINKES")

        assert row.jumlah_pengajuan == 0
        assert row.persen_cair == Decimal("0")

    def test_monitoring_rows(self) -> None:
        tpp = MonitoringTppRow(
            unit_id="DINKES",
            jumlah_asn=10,
            tpp_bruto=Decimal("1000000"),
            tpp_diperhitungkan=Decimal("900000"),
            tpp_diterima=Decimal("850000"),
        )
        pph = MonitoringPph21Row(
            unit_id="DINKES",
            jumlah_asn=10,
            pph21_tpp=Decimal("50000"),
            pph21_final_jaspel=Decimal("10000"),
            pph21_kelebihan_bayar=Decimal("0"),
            total_pph21=Decimal("60000"),
        )
        bpjs = MonitoringBpjsRow(
            unit_id="DINKES",
            jumlah_asn=10,
            bpjs_ppu_1pct=Decimal("10000"),
            bpjs_apbd_4pct=Decimal("40000"),
            total_bpjs=Decimal("50000"),
        )

        assert tpp.tpp_diterima == Decimal("850000")
        assert pph.total_pph21 == Decimal("60000")
        assert bpjs.total_bpjs == Decimal("50000")


class TestDashboardOpenApiContract:
    def test_endpoint_terdaftar(self, client: TestClient) -> None:
        response = client.get("/api/openapi.json")

        assert response.status_code == 200

        paths = set(response.json()["paths"])
        expected = {
            "/api/v1/dashboard/summary",
            "/api/v1/monitoring/tpp",
            "/api/v1/monitoring/pph21",
            "/api/v1/monitoring/bpjs",
        }

        assert expected.issubset(paths), f"Belum terdaftar: {sorted(expected - paths)}"
