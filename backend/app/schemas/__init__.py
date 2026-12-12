"""Skema Pydantic v2 (DTO request/response)."""

from __future__ import annotations

from app.schemas.api_key import (
    ApiAccessLogResponse,
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyResponse,
)
from app.schemas.audit import (
    ActivityLogQuery,
    ActivityLogResponse,
    BackupCreatedResponse,
    BackupLogResponse,
    BackupRequest,
    RestoreRequest,
)
from app.schemas.auth import (
    GoogleLoginRequest,
    TokenResponse,
    UserListQuery,
    UserResponse,
    UserRoleLiteral,
    UserUpdateRequest,
)
from app.schemas.common import (
    HealthResponse,
    MessageResponse,
    PaginatedResponse,
    PaginationMeta,
)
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

__all__ = [
    "ActivityLogQuery",
    "ActivityLogResponse",
    "ApiAccessLogResponse",
    "ApiKeyCreateRequest",
    "ApiKeyCreatedResponse",
    "ApiKeyResponse",
    "BackupCreatedResponse",
    "BackupLogResponse",
    "BackupRequest",
    "CalculationParameterResponse",
    "CalculationParameterUpdateRequest",
    "GoogleLoginRequest",
    "HealthResponse",
    "MaintenanceStatusResponse",
    "MaintenanceUpdateRequest",
    "MaxPeriodResponse",
    "MaxPeriodUpdateRequest",
    "MessageResponse",
    "PaginatedResponse",
    "PaginationMeta",
    "RestoreRequest",
    "TelegramConfigResponse",
    "TelegramConfigUpdateRequest",
    "TelegramTestRequest",
    "TokenResponse",
    "UserListQuery",
    "UserResponse",
    "UserRoleLiteral",
    "UserUpdateRequest",
]
