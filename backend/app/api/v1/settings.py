"""Router Setting: Periode Maksimal, Maintenance, Telegram, Parameter Periode."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_roles, validate_period_format
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError, ServiceUnavailableError
from app.models.system import CalculationParameter
from app.models.user import User
from app.schemas.settings import (
    CalculationParameterResponse,
    CalculationParameterUpdateRequest,
    MaintenanceStatusResponse,
    MaintenanceUpdateRequest,
    MaxPeriodResponse,
    MaxPeriodUpdateRequest,
    TelegramConfigResponse,
    TelegramConfigUpdateRequest,
    TelegramTestRequest,
)
from app.services.audit import log_activity
from app.services.settings_service import (
    get_max_period,
    get_telegram_config,
    is_maintenance_mode,
    set_maintenance_mode,
    set_max_period,
    set_telegram_config,
)
from app.services.telegram import TelegramNotifier

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings", tags=["Settings"])

SUPER_ADMIN_ONLY = ("super_admin",)
ADMIN_PANEL = ("super_admin", "admin_utama")


# ======================================================================
# Periode Maksimal — EKSKLUSIF Super Admin
# ======================================================================
@router.get(
    "/max-period",
    response_model=MaxPeriodResponse,
    summary="Baca Periode Maksimal (Super Admin)",
)
async def read_max_period(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*SUPER_ADMIN_ONLY)),
) -> MaxPeriodResponse:
    return MaxPeriodResponse(max_period=await get_max_period(db))


@router.put(
    "/max-period",
    response_model=MaxPeriodResponse,
    summary="Ubah Periode Maksimal (Super Admin)",
)
async def update_max_period(
    payload: MaxPeriodUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*SUPER_ADMIN_ONLY)),
) -> MaxPeriodResponse:
    previous = await get_max_period(db)
    await set_max_period(db, payload.max_period, updated_by=user.id)

    await log_activity(
        db,
        user=user,
        action="UPDATE_MAX_PERIOD",
        module="settings",
        details={"old": previous, "new": payload.max_period},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    logger.warning(
        "Periode Maksimal diubah %s → %s oleh %s",
        previous,
        payload.max_period,
        user.email,
    )

    return MaxPeriodResponse(max_period=payload.max_period)


# ======================================================================
# Maintenance Mode — Super Admin & Admin Utama
# ======================================================================
@router.get(
    "/maintenance",
    response_model=MaintenanceStatusResponse,
    summary="Status maintenance mode (Super Admin & Admin Utama)",
)
async def read_maintenance(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> MaintenanceStatusResponse:
    from app.services.settings_service import get_setting

    setting = await get_setting(db, "maintenance_mode")

    return MaintenanceStatusResponse(
        maintenance_mode=await is_maintenance_mode(db),
        updated_at=setting.updated_at if setting else None,
    )


@router.put(
    "/maintenance",
    response_model=MaintenanceStatusResponse,
    summary="Toggle maintenance mode (Super Admin & Admin Utama)",
)
async def update_maintenance(
    payload: MaintenanceUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> MaintenanceStatusResponse:
    setting = await set_maintenance_mode(db, payload.maintenance_mode, updated_by=user.id)

    await log_activity(
        db,
        user=user,
        action="TOGGLE_MAINTENANCE",
        module="settings",
        details={"maintenance_mode": payload.maintenance_mode},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(setting)

    return MaintenanceStatusResponse(
        maintenance_mode=payload.maintenance_mode,
        updated_at=setting.updated_at,
    )


# ======================================================================
# Notifikasi Telegram — EKSKLUSIF Super Admin
# ======================================================================
@router.get(
    "/telegram",
    response_model=TelegramConfigResponse,
    summary="Baca konfigurasi Telegram (Super Admin)",
)
async def read_telegram_config(
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*SUPER_ADMIN_ONLY)),
) -> TelegramConfigResponse:
    from app.core.security import mask_secret

    config = await get_telegram_config(db)
    bot_token = config.get("bot_token")

    return TelegramConfigResponse(
        enabled=bool(config.get("enabled", False)),
        chat_id=config.get("chat_id"),
        bot_token_masked=mask_secret(bot_token) if bot_token else None,
        has_token=bool(bot_token),
        updated_at=config.get("updated_at"),
    )


@router.put(
    "/telegram",
    response_model=TelegramConfigResponse,
    summary="Simpan konfigurasi Telegram (Super Admin)",
)
async def update_telegram_config(
    payload: TelegramConfigUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*SUPER_ADMIN_ONLY)),
) -> TelegramConfigResponse:
    from app.core.security import mask_secret

    await set_telegram_config(
        db,
        enabled=payload.enabled,
        chat_id=payload.chat_id,
        bot_token=payload.bot_token,
        updated_by=user.id,
    )

    await log_activity(
        db,
        user=user,
        action="UPDATE_TELEGRAM_CONFIG",
        module="settings",
        details={"enabled": payload.enabled, "chat_id": payload.chat_id},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    config = await get_telegram_config(db)
    bot_token = config.get("bot_token")

    return TelegramConfigResponse(
        enabled=bool(config.get("enabled", False)),
        chat_id=config.get("chat_id"),
        bot_token_masked=mask_secret(bot_token) if bot_token else None,
        has_token=bool(bot_token),
        updated_at=config.get("updated_at"),
    )


@router.post(
    "/telegram/test",
    summary="Kirim pesan uji Telegram (Super Admin)",
)
async def test_telegram(
    payload: TelegramTestRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*SUPER_ADMIN_ONLY)),
) -> dict[str, str]:
    config = await get_telegram_config(db)
    bot_token = config.get("bot_token")
    chat_id = config.get("chat_id")

    if not bot_token or not chat_id:
        raise ServiceUnavailableError(
            "Konfigurasi Telegram belum lengkap (token & chat ID wajib diisi).",
        )

    notifier = TelegramNotifier(bot_token=str(bot_token), chat_id=str(chat_id))
    await notifier.send_message(payload.message)

    await log_activity(
        db,
        user=user,
        action="TEST_TELEGRAM",
        module="settings",
        ip_address=get_client_ip(request),
    )
    await db.commit()

    return {"message": "Pesan uji Telegram berhasil dikirim."}


# ======================================================================
# Parameter Perhitungan per Periode
# ======================================================================
@router.get(
    "/parameters",
    response_model=list[CalculationParameterResponse],
    summary="Daftar parameter perhitungan (per tahun)",
)
async def list_parameters(
    tahun: int = Query(default=settings.max_period_default[:4], ge=2000, le=2100),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*ADMIN_PANEL, "admin_kota", "admin_opd", "audit")),
) -> list[CalculationParameterResponse]:
    result = await db.execute(
        select(CalculationParameter)
        .where(CalculationParameter.periode.like(f"{tahun}-%"))
        .order_by(CalculationParameter.periode),
    )

    return [CalculationParameterResponse.model_validate(row) for row in result.scalars().all()]


@router.get(
    "/parameters/{periode}",
    response_model=CalculationParameterResponse,
    summary="Detail parameter satu periode",
)
async def get_parameter(
    periode: str,
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_roles(*ADMIN_PANEL, "admin_kota", "admin_opd", "audit")),
) -> CalculationParameterResponse:
    validate_period_format(periode)

    result = await db.execute(
        select(CalculationParameter).where(CalculationParameter.periode == periode),
    )
    parameter = result.scalar_one_or_none()

    if parameter is None:
        raise NotFoundError(f"Parameter periode {periode} belum tersedia.")

    return CalculationParameterResponse.model_validate(parameter)


@router.put(
    "/parameters/{periode}",
    response_model=CalculationParameterResponse,
    summary="Ubah parameter perhitungan (Super Admin & Admin Utama)",
)
async def update_parameter(
    periode: str,
    payload: CalculationParameterUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(*ADMIN_PANEL)),
) -> CalculationParameterResponse:
    validate_period_format(periode)

    result = await db.execute(
        select(CalculationParameter).where(CalculationParameter.periode == periode),
    )
    parameter = result.scalar_one_or_none()

    if parameter is None:
        raise NotFoundError(f"Parameter periode {periode} belum tersedia.")

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)

    for field_name, value in changes.items():
        setattr(parameter, field_name, value)

    parameter.updated_by = user.id

    await log_activity(
        db,
        user=user,
        action="UPDATE_CALCULATION_PARAMETER",
        module="settings",
        target_id=periode,
        details={"changes": {key: str(value) for key, value in changes.items()}},
        ip_address=get_client_ip(request),
    )
    await db.commit()
    await db.refresh(parameter)

    return CalculationParameterResponse.model_validate(parameter)
