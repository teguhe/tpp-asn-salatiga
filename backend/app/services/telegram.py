"""Notifier Telegram Bot (async).

Token bot diambil dari konfigurasi terenkripsi (`system_settings`) atau
`.env`. Kegagalan jaringan tidak boleh menggagalkan transaksi bisnis.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"


class TelegramNotifier:
    """Klien pengirim pesan Telegram."""

    def __init__(
        self,
        *,
        bot_token: str,
        chat_id: str | None = None,
        timeout: int | None = None,
    ) -> None:
        if not bot_token:
            raise ServiceUnavailableError("Token bot Telegram belum dikonfigurasi.")

        self._bot_token = bot_token
        self._chat_id = chat_id
        self._timeout = timeout or settings.telegram_timeout

    async def send_message(
        self,
        text: str,
        *,
        chat_id: str | None = None,
        parse_mode: str | None = "HTML",
    ) -> dict[str, Any]:
        """Kirim pesan teks; lempar `ServiceUnavailableError` bila gagal."""
        target_chat = chat_id or self._chat_id

        if not target_chat:
            raise ServiceUnavailableError("Chat ID Telegram belum dikonfigurasi.")

        url = f"{TELEGRAM_API_BASE}/bot{self._bot_token}/sendMessage"
        payload: dict[str, Any] = {"chat_id": target_chat, "text": text}

        if parse_mode:
            payload["parse_mode"] = parse_mode

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                data: dict[str, Any] = response.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:300] if exc.response is not None else str(exc)
            logger.error("Telegram menolak permintaan: %s", detail)
            raise ServiceUnavailableError(
                f"Telegram menolak permintaan (HTTP {exc.response.status_code}).",
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("Gagal menghubungi Telegram: %s", exc)
            raise ServiceUnavailableError("Gagal menghubungi API Telegram.") from exc

        if not data.get("ok", False):
            raise ServiceUnavailableError("Telegram mengembalikan status gagal.")

        return data


def build_alert_message(*, event: str, detail: str, actor: str | None = None) -> str:
    """Susun pesan alert terformat HTML."""
    actor_line = f"\n<b>Oleh:</b> {actor}" if actor else ""

    return (
        "<b>e-TPP ASN — Pemerintah Kota Salatiga</b>\n"
        f"<b>Event:</b> {event}{actor_line}\n"
        f"{detail}"
    )


async def send_alert(
    *,
    bot_token: str | None,
    chat_id: str | None,
    event: str,
    detail: str,
    actor: str | None = None,
    enabled: bool = True,
) -> bool:
    """Kirim alert Telegram bila diaktifkan; kembalikan status terkirim."""
    if not enabled or not bot_token or not chat_id:
        logger.debug("Telegram notifier dinonaktifkan/tidak lengkap — alert dilewati.")
        return False

    notifier = TelegramNotifier(bot_token=bot_token, chat_id=chat_id)

    try:
        await notifier.send_message(build_alert_message(event=event, detail=detail, actor=actor))
    except ServiceUnavailableError:
        logger.exception("Gagal mengirim alert Telegram.")
        return False

    return True
