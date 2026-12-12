"""Router agregat untuk versi API v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    api_keys,
    audit,
    auth,
    backup,
    dashboard,
    exports,
    external,
    health,
    master_import,
    masters,
    pencairan,
    pengajuan,
    ptkp,
    recipients,
    settings,
    special_final,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(settings.router)
api_router.include_router(masters.router)
api_router.include_router(recipients.router)
api_router.include_router(ptkp.router)
api_router.include_router(special_final.router)
api_router.include_router(master_import.router)
api_router.include_router(pengajuan.router)
api_router.include_router(pencairan.router)
api_router.include_router(exports.router)
api_router.include_router(external.router)
api_router.include_router(users.router)
api_router.include_router(audit.router)
api_router.include_router(api_keys.router)
api_router.include_router(backup.router)

__all__ = ["api_router"]
