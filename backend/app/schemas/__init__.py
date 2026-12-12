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
from app.schemas.external import (
    RecipientResponse,
    RecipientSyncRequest,
    RecipientSyncResponse,
)
from app.schemas.ptkp import (
    PtkpAddNewRequest,
    PtkpAnnualCreate,
    PtkpAnnualResponse,
    PtkpAnnualUpdate,
    PtkpImportError,
    PtkpImportResponse,
    PtkpLockRequest,
    PtkpLockResponse,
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
from app.schemas.tpp_besaran import (
    JenisJabatanLiteral,
    TppBesaranBulkItem,
    TppBesaranBulkRequest,
    TppBesaranBulkResponse,
    TppBesaranCreate,
    TppBesaranResponse,
    TppBesaranSummaryRow,
    TppBesaranUpdate,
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
    "JenisJabatanLiteral",
    "MaintenanceStatusResponse",
    "MaintenanceUpdateRequest",
    "MaxPeriodResponse",
    "MaxPeriodUpdateRequest",
    "MessageResponse",
    "PaginatedResponse",
    "PaginationMeta",
    "PtkpAddNewRequest",
    "PtkpAnnualCreate",
    "PtkpAnnualResponse",
    "PtkpAnnualUpdate",
    "PtkpImportError",
    "PtkpImportResponse",
    "PtkpLockRequest",
    "PtkpLockResponse",
    "RecipientResponse",
    "RecipientSyncRequest",
    "RecipientSyncResponse",
    "RestoreRequest",
    "TelegramConfigResponse",
    "TelegramConfigUpdateRequest",
    "TelegramTestRequest",
    "TokenResponse",
    "TppBesaranBulkItem",
    "TppBesaranBulkRequest",
    "TppBesaranBulkResponse",
    "TppBesaranCreate",
    "TppBesaranResponse",
    "TppBesaranSummaryRow",
    "TppBesaranUpdate",
    "UserListQuery",
    "UserResponse",
    "UserRoleLiteral",
    "UserUpdateRequest",
]
