"""Router autentikasi Google (Firebase) & profil pengguna."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import GoogleLoginRequest, TokenResponse, UserResponse
from app.services.audit import log_activity
from app.services.firebase import firebase_auth_service
from app.services.user_service import upsert_firebase_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/google-login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Login Google (verifikasi Firebase ID token)",
    description=(
        "Memverifikasi Firebase ID token, menyinkronkan profil/foto Google, "
        "lalu menerbitkan JWT aplikasi. `teguhe@gmail.com` otomatis menjadi "
        "Super Admin aktif."
    ),
)
async def google_login(
    payload: GoogleLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Tukar Firebase ID token menjadi JWT aplikasi."""
    identity = firebase_auth_service.verify_id_token(payload.id_token)
    user = await upsert_firebase_user(db, identity)

    if not user.is_active:
        raise ForbiddenError(
            "Akun Anda belum diaktifkan. Hubungi Administrator untuk persetujuan.",
        )

    await log_activity(
        db,
        user=user,
        action="LOGIN",
        module="auth",
        details={"email": user.email, "role": user.role},
        ip_address=get_client_ip(request),
    )
    await db.commit()

    access_token = create_access_token(
        user_id=user.id,
        email=user.email,
        role=user.role,
        unit_id=user.unit_id,
    )

    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Profil pengguna aktif",
)
async def read_current_user(user: User = Depends(get_current_user)) -> UserResponse:
    """Kembalikan profil pengguna dari JWT aktif."""
    return UserResponse.model_validate(user)
