"""Service pengaturan sistem (key-value di `system_settings`).

Mencakup: Periode Maksimal, Maintenance Mode, dan konfigurasi Telegram
(token dienkripsi AES-256-GCM sebelum disimpan).
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.system import SystemSetting
from app.services.encryption import get_encryption_service

logger = logging.getLogger(__name__)

KEY_MAX_PERIOD = "max_period"
KEY_MAINTENANCE_MODE = "maintenance_mode"
KEY_TELEGRAM_CONFIG = "telegram_config"


async def get_setting(db: AsyncSession, key: str) -> SystemSetting | None:
    """Ambil satu baris setting berdasarkan key."""
    return await db.get(SystemSetting, key)


async def get_setting_json(db: AsyncSession, key: str) -> dict[str, Any] | None:
    """Ambil `value_json` sebuah setting (None bila tidak ada)."""
    setting = await get_setting(db, key)

    if setting is None or not isinstance(setting.value_json, dict):
        return None

    return dict(setting.value_json)


async def upsert_setting(
    db: AsyncSession,
    key: str,
    *,
    value_json: Any | None = None,
    value_text: str | None = None,
    is_encrypted: bool = False,
    updated_by: int | None = None,
) -> SystemSetting:
    """Buat/perbarui satu setting (tanpa commit)."""
    setting = await get_setting(db, key)

    if setting is None:
        setting = SystemSetting(key=key)
        db.add(setting)

    setting.value_json = value_json
    setting.value_text = value_text
    setting.is_encrypted = is_encrypted
    setting.updated_by = updated_by
    setting.updated_at = datetime.now(UTC)

    return setting


# ----------------------------------------------------------------------
# Periode Maksimal
# ----------------------------------------------------------------------
async def get_max_period(db: AsyncSession) -> str:
    """Periode maksimal yang berlaku (fallback ke default `.env`)."""
    config = await get_setting_json(db, KEY_MAX_PERIOD)

    if config and isinstance(config.get("max_period"), str):
        return str(config["max_period"])

    setting = await get_setting(db, KEY_MAX_PERIOD)

    if setting and setting.value_text:
        return setting.value_text

    return settings.max_period_default


async def set_max_period(
    db: AsyncSession,
    max_period: str,
    *,
    updated_by: int | None,
) -> SystemSetting:
    """Simpan Periode Maksimal (belum commit)."""
    return await upsert_setting(
        db,
        KEY_MAX_PERIOD,
        value_text=max_period,
        value_json={"max_period": max_period},
        updated_by=updated_by,
    )


# ----------------------------------------------------------------------
# Maintenance Mode
# ----------------------------------------------------------------------
async def is_maintenance_mode(db: AsyncSession) -> bool:
    """Baca status maintenance mode."""
    config = await get_setting_json(db, KEY_MAINTENANCE_MODE)

    if config is not None:
        return bool(config.get("enabled", False))

    setting = await get_setting(db, KEY_MAINTENANCE_MODE)

    if setting and setting.value_text:
        return setting.value_text.strip().lower() in {"true", "1", "yes", "on"}

    return settings.maintenance_mode_default


async def set_maintenance_mode(
    db: AsyncSession,
    enabled: bool,
    *,
    updated_by: int | None,
) -> SystemSetting:
    """Ubah status maintenance mode (belum commit)."""
    return await upsert_setting(
        db,
        KEY_MAINTENANCE_MODE,
        value_text="true" if enabled else "false",
        value_json={"enabled": enabled},
        updated_by=updated_by,
    )


# ----------------------------------------------------------------------
# Telegram
# ----------------------------------------------------------------------
async def get_telegram_config(db: AsyncSession) -> dict[str, Any]:
    """Baca konfigurasi Telegram (token didekripsi bila ada)."""
    payload = await get_setting_json(db, KEY_TELEGRAM_CONFIG) or {}
    token_encrypted = payload.get("bot_token_enc")
    bot_token: str | None = None

    if isinstance(token_encrypted, str) and token_encrypted:
        try:
            bot_token = get_encryption_service().decrypt(token_encrypted)
        except Exception:  # noqa: BLE001 - kunci berubah/data rusak
            logger.exception("Gagal mendekripsi token Telegram tersimpan.")
            bot_token = None

    setting = await get_setting(db, KEY_TELEGRAM_CONFIG)

    return {
        "enabled": bool(payload.get("enabled", settings.telegram_enabled)),
        "chat_id": payload.get("chat_id") or settings.telegram_chat_id,
        "bot_token": bot_token,
        "updated_at": setting.updated_at if setting else None,
    }


async def set_telegram_config(
    db: AsyncSession,
    *,
    enabled: bool,
    chat_id: str | None,
    bot_token: str | None,
    updated_by: int | None,
) -> dict[str, Any]:
    """Simpan konfigurasi Telegram; token dienkripsi (belum commit).

    `bot_token` yang kosong/None berarti mempertahankan token tersimpan.
    """
    existing = await get_setting_json(db, KEY_TELEGRAM_CONFIG) or {}
    token_encrypted = existing.get("bot_token_enc")

    if bot_token:
        token_encrypted = get_encryption_service().encrypt(bot_token)

    payload = {
        "enabled": bool(enabled),
        "chat_id": chat_id,
        "bot_token_enc": token_encrypted,
    }

    await upsert_setting(
        db,
        KEY_TELEGRAM_CONFIG,
        value_text=chat_id,
        value_json=payload,
        is_encrypted=True,
        updated_by=updated_by,
    )

    return {
        "enabled": payload["enabled"],
        "chat_id": payload["chat_id"],
        "bot_token": bot_token,
    }
