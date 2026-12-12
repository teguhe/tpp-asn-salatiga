"""Konfigurasi pytest & fixture bersama.

Environment di-set SEBELUM modul aplikasi diimpor agar `Settings`
membaca konfigurasi pengujian yang benar.
"""

from __future__ import annotations

import os

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("FIREBASE_MOCK_MODE", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789-abcdefghijklmnop")
os.environ.setdefault("APP_MASTER_ENCRYPTION_KEY", "test-master-encryption-key")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://tester:tester@localhost:5432/tpp_test",
)

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    """Klien HTTP uji (menjalankan lifespan aplikasi).

    Dependency database diganti stub `None` agar unit test tidak
    membutuhkan PostgreSQL sungguhan.
    """
    from app.core.database import get_db  # noqa: PLC0415
    from app.main import app  # noqa: PLC0415

    async def _fake_db() -> Iterator[None]:
        yield None

    app.dependency_overrides[get_db] = _fake_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_db, None)
