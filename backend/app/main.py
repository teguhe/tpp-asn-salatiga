"""Entry point aplikasi FastAPI e-TPP ASN Pemerintah Kota Salatiga.

Phase 1 hanya menyiapkan kerangka aplikasi (health-check, CORS, dan
dokumentasi OpenAPI). Seluruh modul bisnis (RBAC, Master Data,
Calculation Engine, Penetapan Pencairan, dan Outbound API) akan
diimplementasikan pada phase berikutnya sesuai `tasks.md`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Siklus hidup aplikasi.

    Phase 2 akan menginisialisasi engine SQLAlchemy, connection pool, dan
    seeder regulasi di sini.
    """
    # TODO(Phase 2): inisialisasi koneksi database & seeder.
    yield
    # TODO(Phase 2): dispose engine & tutup koneksi.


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
    )

    application.include_router(api_router, prefix="/api/v1")

    return application


app = create_application()
