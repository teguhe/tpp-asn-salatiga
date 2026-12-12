"""Entry point aplikasi FastAPI e-TPP ASN Pemerintah Kota Salatiga.

Phase 3 menambahkan: autentikasi Google/Firebase, RBAC + guard
(maintenance & periode maksimal), audit trail, setting (periode maksimal,
Telegram, parameter), master pengguna, API key Outbound, serta backup
terenkripsi.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import dispose_engine
from app.core.exceptions import AppError

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)-8s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Siklus hidup aplikasi: startup & graceful shutdown."""
    logger.info(
        "Menjalankan %s v%s (env=%s, build=%s)",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        settings.app_build,
    )

    if settings.firebase_mock_mode:
        logger.warning(
            "MODE MOCK AKTIF — autentikasi Firebase tidak diverifikasi. "
            "Jangan gunakan konfigurasi ini di produksi.",
        )

    yield

    await dispose_engine()
    logger.info("Aplikasi berhenti dengan bersih.")


def create_application() -> FastAPI:
    """Factory aplikasi FastAPI (memudahkan pengujian)."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "REST API e-TPP ASN Pemerintah Kota Salatiga. "
            "Mencakup perhitungan TPP, PPh 21, BPJS Kesehatan, "
            "Penetapan Pencairan, dan Outbound REST API."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        debug=settings.debug,
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time"],
    )

    # ------------------------------------------------------------------
    # Exception handler seragam: { "detail": ..., "code": ... }
    # ------------------------------------------------------------------
    @application.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        payload: dict[str, object] = {"detail": exc.message, "code": exc.code}

        if exc.details is not None:
            payload["details"] = exc.details

        return JSONResponse(status_code=exc.status_code, content=payload)

    @application.get("/healthz", include_in_schema=False)
    async def healthz() -> dict[str, str]:
        """Health-check ringan untuk container (tanpa DB)."""
        return {"status": "ok"}

    application.include_router(api_router, prefix="/api/v1")

    return application


app = create_application()

__all__ = ["app", "create_application"]
