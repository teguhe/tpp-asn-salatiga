"""QA guard: dependency FastAPI & kepemilikan OPD menolak akses tidak sah."""

from __future__ import annotations

from typing import Any

import pytest
from app.api.deps import (
    GLOBAL_SCOPE_ROLES,
    permission_granted,
    require_permission,
    require_roles,
)
from app.core.exceptions import ForbiddenError
from app.models.user import User
from app.services.pengajuan_service import ensure_unit_access


def make_user(
    role: str,
    unit_id: str | None = None,
    permissions: Any = None,
) -> User:
    """Bangun objek User in-memory (tanpa database)."""
    return User(
        email=f"{role}@salatiga.go.id",
        full_name="Pengguna Uji",
        role=role,
        unit_id=unit_id,
        custom_permissions=permissions,
        is_active=True,
    )


class TestRequireRolesDependency:
    async def test_peran_diizinkan_lolos(self) -> None:
        dependency = require_roles("super_admin", "admin_utama")
        user = make_user("admin_utama")

        assert await dependency(user=user) is user

    @pytest.mark.parametrize("role", ["admin_kota", "admin_opd", "audit"])
    async def test_peran_lain_ditolak(self, role: str) -> None:
        dependency = require_roles("super_admin")

        with pytest.raises(ForbiddenError):
            await dependency(user=make_user(role))


class TestRequirePermissionDependency:
    async def test_super_admin_selalu_lolos(self) -> None:
        dependency = require_permission("settings.max-period")

        assert await dependency(user=make_user("super_admin")) is not None

    async def test_admin_kota_dengan_checklist_lolos(self) -> None:
        dependency = require_permission("settings.parameter")
        user = make_user("admin_kota", permissions=["settings.parameter"])

        assert await dependency(user=user) is user

    async def test_admin_kota_tanpa_checklist_ditolak(self) -> None:
        dependency = require_permission("settings.backup")

        with pytest.raises(ForbiddenError):
            await dependency(user=make_user("admin_kota", permissions=["settings.parameter"]))

    async def test_admin_opd_selalu_ditolak_menu_kustom(self) -> None:
        dependency = require_permission("settings.parameter")

        with pytest.raises(ForbiddenError):
            await dependency(user=make_user("admin_opd", permissions=["settings.parameter"]))


class TestEnsureUnitAccess:
    @pytest.mark.parametrize("role", sorted(GLOBAL_SCOPE_ROLES))
    def test_global_scope_boleh_semua_opd(self, role: str) -> None:
        ensure_unit_access(make_user(role), "DINKES")

    def test_admin_opd_boleh_unit_sendiri(self) -> None:
        ensure_unit_access(make_user("admin_opd", unit_id="DINKES"), "DINKES")

    def test_admin_opd_dilarang_unit_lain(self) -> None:
        with pytest.raises(ForbiddenError):
            ensure_unit_access(make_user("admin_opd", unit_id="DINKES"), "SETDA")

    def test_admin_opd_tanpa_unit_dilarang(self) -> None:
        with pytest.raises(ForbiddenError):
            ensure_unit_access(make_user("admin_opd", unit_id=None), "DINKES")

    def test_audit_termasuk_scope_baca_global(self) -> None:
        assert "audit" in GLOBAL_SCOPE_ROLES
        ensure_unit_access(make_user("audit", unit_id="DINKES"), "DINKES")


class TestPermissionMatrixConsistency:
    def test_admin_opd_tidak_pernah_dapat_menu_setting(self) -> None:
        for permission in ("settings.max-period", "settings.telegram", "settings.backup"):
            assert permission_granted("admin_opd", [], permission) is False

    def test_audit_hanya_baca(self) -> None:
        for permission in ("masters.read", "settings.parameter"):
            assert permission_granted("audit", [], permission) is False
