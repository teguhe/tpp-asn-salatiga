"""Konfigurasi terpusat aplikasi e-TPP ASN.

Seluruh nilai dibaca dari environment / file `.env` sehingga tidak ada
kredensial yang di-hardcode di dalam source code.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Skema konfigurasi aplikasi (12-factor)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Identitas aplikasi ---
    app_name: str = "e-TPP ASN Pemerintah Kota Salatiga"
    app_env: Literal["development", "staging", "production"] = "development"
    app_version: str = "1.0.0"
    app_build: str = "2026.12.12-phase3"
    debug: bool = False
    tz: str = "Asia/Jakarta"

    # --- HTTP server ---
    # 0.0.0.0 diperlukan agar Uvicorn dapat diakses dari luar container Docker.
    backend_host: str = "0.0.0.0"  # noqa: S104
    backend_port: int = 8000
    backend_workers: int = 2
    cors_origins: str = "http://localhost:5173"

    # --- Database eksternal (PostgreSQL 16) ---
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/tpp_asn_salatiga"
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # --- Keamanan sesi & JWT ---
    secret_key: str = Field(default="change-me-in-env", min_length=8)
    access_token_expire_minutes: int = 480
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "e-tpp-asn-salatiga"
    super_admin_email: str = "teguhe@gmail.com"

    # --- Enkripsi rahasia (token Telegram, backup) ---
    app_master_encryption_key: str | None = None

    # --- Firebase Admin ---
    firebase_mock_mode: bool = True
    firebase_project_id: str | None = None
    firebase_client_email: str | None = None
    firebase_private_key: str | None = None
    firebase_credentials_path: str | None = None

    # --- Pengguna mock (hanya saat `firebase_mock_mode = true`) ---
    mock_user_email: str = "teguhe@gmail.com"
    mock_user_name: str = "Teguh Prasetyo"

    # --- API Penerima TPP (Pull API eksternal) ---
    external_tpp_api_url: str | None = None
    external_tpp_api_token: str | None = None
    external_tpp_api_timeout: int = 30
    external_tpp_api_mock: bool = True

    # --- Telegram Bot ---
    telegram_enabled: bool = False
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    telegram_timeout: int = 10

    # --- Backup terenkripsi ---
    backup_dir: str = "./backups"
    backup_retention_days: int = 30
    pg_dump_path: str = "pg_dump"
    pg_restore_path: str = "pg_restore"

    # --- Mesin PDF (cetak F4) ---
    # auto      : WeasyPrint bila tersedia, jika tidak fallback Chromium (Playwright)
    # weasyprint: paksa WeasyPrint (produksi Docker)
    # chromium  : paksa Chromium/Playwright (pengembangan Windows tanpa GTK)
    pdf_renderer: Literal["auto", "weasyprint", "chromium"] = "auto"

    # --- Default setting aplikasi ---
    max_period_default: str = "2027-12"
    maintenance_mode_default: bool = False

    @property
    def cors_origins_list(self) -> list[str]:
        """Ubah daftar origin berformat CSV menjadi list yang bersih."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def encryption_seed(self) -> str:
        """Seed enkripsi: kunci master khusus, fallback ke `secret_key`."""
        return self.app_master_encryption_key or self.secret_key

    @model_validator(mode="after")
    def _guard_production_defaults(self) -> Settings:
        """Cegah konfigurasi tidak aman terbawa ke produksi."""
        if self.is_production and self.firebase_mock_mode:
            raise ValueError(
                "firebase_mock_mode tidak boleh aktif saat APP_ENV=production. "
                "Atur FIREBASE_MOCK_MODE=false dan lengkapi kredensial Firebase."
            )

        if self.is_production and self.secret_key == "change-me-in-env":  # noqa: S105
            raise ValueError("SECRET_KEY wajib diganti sebelum menjalankan mode produksi.")

        return self


@lru_cache
def get_settings() -> Settings:
    """Cache instance settings agar tidak dibaca berulang kali."""
    return Settings()


settings: Settings = get_settings()
