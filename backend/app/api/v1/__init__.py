"""Router agregat untuk versi API v1."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import health

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])

__all__ = ["api_router"]
