"""Endpoint health-check untuk container, load balancer, dan monitoring."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter()


@router.get(
    "/health",
    summary="Health check aplikasi",
    description="Mengembalikan status layanan beserta metadata build aplikasi.",
)
async def health_check() -> dict[str, str]:
    """Status kesehatan aplikasi (dipakai Docker healthcheck & Nginx)."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "build": settings.app_build,
        "environment": settings.app_env,
        "timestamp": datetime.now(UTC).isoformat(),
    }
