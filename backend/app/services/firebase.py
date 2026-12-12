"""Verifikasi Firebase ID token (Google Sign-In).

Mendukung dua mode:
- `firebase_mock_mode = true` → identitas mock untuk pengembangan lokal
  (WAJIB dimatikan di produksi, ditegakkan oleh `Settings`).
- Mode produksi → verifikasi nyata via Firebase Admin SDK.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError, UnauthorizedError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class FirebaseIdentity:
    """Identitas pengguna hasil verifikasi token."""

    uid: str
    email: str
    full_name: str
    photo_url: str | None = None


class FirebaseAuthService:
    """Pembungkus Firebase Admin SDK dengan inisialisasi lazy."""

    def __init__(self) -> None:
        self._initialized = False

    # ------------------------------------------------------------------
    # Inisialisasi SDK (hanya pada mode produksi)
    # ------------------------------------------------------------------
    def _ensure_initialized(self) -> None:
        if self._initialized:
            return

        try:
            import firebase_admin
            from firebase_admin import credentials
        except ImportError as exc:  # pragma: no cover - dependency produksi
            raise ServiceUnavailableError(
                "firebase-admin belum terpasang pada environment ini.",
            ) from exc

        if firebase_admin._apps:  # noqa: SLF001 - API resmi SDK
            self._initialized = True
            return

        try:
            if settings.firebase_credentials_path:
                credential = credentials.Certificate(settings.firebase_credentials_path)
            elif (
                settings.firebase_project_id
                and settings.firebase_client_email
                and settings.firebase_private_key
            ):
                credential = credentials.Certificate(
                    {
                        "type": "service_account",
                        "project_id": settings.firebase_project_id,
                        "client_email": settings.firebase_client_email,
                        "private_key": settings.firebase_private_key.replace("\\n", "\n"),
                        "token_uri": "https://oauth2.googleapis.com/token",
                    },
                )
            else:
                raise ServiceUnavailableError(
                    "Kredensial Firebase Admin belum dikonfigurasi pada `.env`.",
                )

            firebase_admin.initialize_app(credential)
        except ServiceUnavailableError:
            raise
        except Exception as exc:  # pragma: no cover - error SDK eksternal
            logger.exception("Gagal menginisialisasi Firebase Admin SDK.")
            raise ServiceUnavailableError("Gagal menginisialisasi Firebase Admin.") from exc

        self._initialized = True

    # ------------------------------------------------------------------
    # Verifikasi token
    # ------------------------------------------------------------------
    def verify_id_token(self, id_token: str) -> FirebaseIdentity:
        """Verifikasi ID token Firebase dan kembalikan identitas pengguna."""
        if not id_token or not id_token.strip():
            raise UnauthorizedError("ID token tidak boleh kosong.")

        if settings.firebase_mock_mode:
            return self._mock_identity(id_token)

        self._ensure_initialized()

        from firebase_admin import auth as firebase_auth

        try:
            decoded: dict[str, Any] = firebase_auth.verify_id_token(id_token, check_revoked=True)
        except Exception as exc:  # pragma: no cover - error SDK eksternal
            logger.warning("Verifikasi ID token Firebase gagal: %s", exc)
            raise UnauthorizedError("ID token Firebase tidak valid atau kedaluwarsa.") from exc

        email = decoded.get("email")

        if not email:
            raise UnauthorizedError("Akun Google tidak memiliki alamat email.")

        return FirebaseIdentity(
            uid=str(decoded.get("uid") or decoded.get("sub") or ""),
            email=str(email).lower(),
            full_name=str(decoded.get("name") or email.split("@")[0]),
            photo_url=decoded.get("picture"),
        )

    # ------------------------------------------------------------------
    # Mode mock (pengembangan lokal)
    # ------------------------------------------------------------------
    @staticmethod
    def _mock_identity(id_token: str) -> FirebaseIdentity:
        """Identitas deterministik dari token mock (khusus pengembangan)."""
        digest = hashlib.sha256(id_token.encode("utf-8")).hexdigest()[:16]

        return FirebaseIdentity(
            uid=f"mock-{digest}",
            email=settings.mock_user_email.lower(),
            full_name=settings.mock_user_name,
            photo_url=None,
        )


firebase_auth_service = FirebaseAuthService()
