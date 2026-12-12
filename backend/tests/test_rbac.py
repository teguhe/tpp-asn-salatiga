"""Test aturan RBAC, guard maintenance, dan validasi periode."""

from __future__ import annotations

import pytest
from app.api.deps import (
    maintenance_allowed,
    permission_granted,
    role_is_allowed,
    validate_period_format,
)
from app.core.exceptions import BadRequestError

ALL_ROLES = frozenset({"super_admin", "admin_utama", "admin_kota", "admin_opd", "audit"})


class TestRoleIsAllowed:
    @pytest.mark.parametrize("role", sorted(ALL_ROLES))
    def test_semua_role_dikenal(self, role: str) -> None:
        assert role_is_allowed(role, ALL_ROLES) is True

    def test_role_salah_ditolak(self) -> None:
        assert role_is_allowed("admin_opd", frozenset({"super_admin"})) is False

    def test_none_ditolak(self) -> None:
        assert role_is_allowed(None, ALL_ROLES) is False


class TestPermissionGranted:
    def test_super_admin_selalu_boleh(self) -> None:
        assert permission_granted("super_admin", [], "settings.max-period") is True

    def test_admin_utama_selalu_boleh(self) -> None:
        assert permission_granted("admin_utama", None, "settings.backup") is True

    def test_admin_kota_dengan_checklist(self) -> None:
        permissions = ["settings.parameter", "masters.read"]

        assert permission_granted("admin_kota", permissions, "settings.parameter") is True
        assert permission_granted("admin_kota", permissions, "settings.max-period") is False

    def test_admin_kota_format_dict(self) -> None:
        permissions = {"settings.parameter": True, "settings.backup": False}

        assert permission_granted("admin_kota", permissions, "settings.parameter") is True
        assert permission_granted("admin_kota", permissions, "settings.backup") is False

    def test_admin_opd_tidak_punya_akses_menu(self) -> None:
        permissions = ["settings.parameter"]

        assert permission_granted("admin_opd", permissions, "settings.parameter") is False


class TestMaintenanceGuard:
    def test_tidak_maintenance_semua_boleh(self) -> None:
        for role in ALL_ROLES:
            assert maintenance_allowed(role, is_maintenance=False) is True

    def test_maintenance_super_admin_dan_admin_utama_bypass(self) -> None:
        assert maintenance_allowed("super_admin", is_maintenance=True) is True
        assert maintenance_allowed("admin_utama", is_maintenance=True) is True

    def test_maintenance_role_lain_diblokir(self) -> None:
        for role in ("admin_kota", "admin_opd", "audit"):
            assert maintenance_allowed(role, is_maintenance=True) is False


class TestPeriodValidation:
    @pytest.mark.parametrize("periode", ["2026-01", "2026-12", "2027-13", "2027-14"])
    def test_periode_valid(self, periode: str) -> None:
        assert validate_period_format(periode) == periode

    @pytest.mark.parametrize("periode", ["2026-00", "2026-15", "2026-1", "26-01", "", "2026/01"])
    def test_periode_invalid(self, periode: str) -> None:
        with pytest.raises(BadRequestError):
            validate_period_format(periode)
