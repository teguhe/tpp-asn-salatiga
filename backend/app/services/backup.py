"""Service backup & restore database terenkripsi.

Alur backup:
    pg_dump → ZIP (deflate) → AES-256-GCM → `*.zip.enc` + checksum SHA-256

Restore:
    dekripsi → ekstrak ZIP ke direktori sementara → `pg_restore --clean`

Database berada di luar Docker sehingga koneksi dibangun dari `DATABASE_URL`.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import shutil
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError
from app.models.audit import BackupLog
from app.services.encryption import get_encryption_service

logger = logging.getLogger(__name__)

ENCRYPTION_ALGO = "AES-256-GCM"


def _build_pg_connection() -> tuple[list[str], dict[str, str]]:
    """Bangun argumen koneksi libpq (`pg_dump`/`pg_restore`)."""
    url = make_url(settings.database_url)

    if not url.host or not url.database:
        raise ServiceUnavailableError("DATABASE_URL tidak lengkap untuk backup.")

    args = [
        "--host",
        str(url.host),
        "--port",
        str(url.port or 5432),
        "--username",
        str(url.username or "postgres"),
        str(url.database),
    ]

    env = {"PGPASSWORD": str(url.password or "")}

    return args, env


def _backup_directory() -> Path:
    """Direktori penyimpanan backup (dibuat bila belum ada)."""
    directory = Path(settings.backup_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)

    return directory


def _sha256_file(path: Path) -> str:
    """Hitung checksum SHA-256 sebuah file."""
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


async def create_backup(
    db: AsyncSession,
    *,
    created_by: int | None,
    label: str | None = None,
) -> dict[str, Any]:
    """Jalankan backup terenkripsi dan catat ke `backup_logs`."""
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    slug = (label or "backup").replace(" ", "_")[:40]
    filename = f"tpp-asn-{timestamp}-{slug}.zip.enc"
    backup_dir = _backup_directory()
    final_path = backup_dir / filename
    connection_args, env = _build_pg_connection()

    with tempfile.TemporaryDirectory(prefix="tpp-backup-") as temp_dir:
        temp_path = Path(temp_dir)
        dump_path = temp_path / "database.sql"
        zip_path = temp_path / "database.zip"

        command = [
            settings.pg_dump_path,
            *connection_args,
            "--no-owner",
            "--no-privileges",
            "--format=plain",
            f"--file={dump_path}",
        ]

        logger.info("Menjalankan pg_dump → %s", dump_path)

        try:
            process = await asyncio.create_subprocess_exec(  # noqa: S603
                *command,
                env={**env, "PGCLIENTENCODING": "UTF8"},
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _stdout, stderr = await process.communicate()
        except FileNotFoundError as exc:
            raise ServiceUnavailableError(
                f"`{settings.pg_dump_path}` tidak ditemukan pada server.",
            ) from exc

        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace")[:500]
            raise ServiceUnavailableError(f"pg_dump gagal: {message}")

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(dump_path, arcname="database.sql")

        plaintext = zip_path.read_bytes()
        encrypted = get_encryption_service().encrypt_bytes(plaintext)
        final_path.write_bytes(encrypted)

    checksum = _sha256_file(final_path)
    size_bytes = final_path.stat().st_size

    db.add(
        BackupLog(
            filename=filename,
            file_size_bytes=size_bytes,
            encryption_algo=ENCRYPTION_ALGO,
            action_type="BACKUP",
            status="SUCCESS",
            created_by=created_by,
            created_at=datetime.now(UTC),
        ),
    )
    await db.commit()

    logger.info("Backup selesai: %s (%s bytes)", filename, size_bytes)

    return {
        "filename": filename,
        "size_bytes": size_bytes,
        "encryption_algo": ENCRYPTION_ALGO,
        "checksum_sha256": checksum,
        "created_at": datetime.now(UTC),
    }


async def restore_backup(
    db: AsyncSession,
    *,
    filename: str,
    created_by: int | None,
) -> dict[str, Any]:
    """Pulihkan database dari file backup terenkripsi.

    PERINGATAN: operasi ini menimpa data yang ada (`pg_restore --clean`).
    """
    if Path(filename).name != filename:
        raise BadRequestError("Nama file backup tidak valid.")

    backup_path = _backup_directory() / filename

    if not backup_path.is_file():
        raise NotFoundError("File backup tidak ditemukan pada server.")

    connection_args, env = _build_pg_connection()

    with tempfile.TemporaryDirectory(prefix="tpp-restore-") as temp_dir:
        temp_path = Path(temp_dir)
        zip_path = temp_path / "database.zip"
        sql_path = temp_path / "database.sql"

        try:
            encrypted = backup_path.read_bytes()
            zip_path.write_bytes(get_encryption_service().decrypt_bytes(encrypted))
        except Exception as exc:  # noqa: BLE001 - dekripsi/format
            raise BadRequestError("Gagal mendekripsi file backup.") from exc

        try:
            with zipfile.ZipFile(zip_path) as archive:
                archive.extract("database.sql", temp_path)
        except (zipfile.BadZipFile, KeyError) as exc:
            raise BadRequestError("Struktur arsip backup tidak valid.") from exc

        # pg_restore tidak dapat membaca format plain langsung dari file;
        # gunakan psql untuk mengeksekusi dump SQL.
        psql_command = [
            "psql",
            *connection_args,
            "--quiet",
            "--set",
            "ON_ERROR_STOP=1",
            f"--file={sql_path}",
        ]

        logger.warning("Memulai restore database dari %s", filename)

        try:
            process = await asyncio.create_subprocess_exec(  # noqa: S603
                *psql_command,
                env={**env, "PGCLIENTENCODING": "UTF8"},
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _stdout, stderr = await process.communicate()
        except FileNotFoundError as exc:
            raise ServiceUnavailableError("`psql` tidak tersedia pada server.") from exc

        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace")[:500]
            raise ServiceUnavailableError(f"Restore gagal: {message}")

    db.add(
        BackupLog(
            filename=filename,
            file_size_bytes=backup_path.stat().st_size,
            encryption_algo=ENCRYPTION_ALGO,
            action_type="RESTORE",
            status="SUCCESS",
            created_by=created_by,
            created_at=datetime.now(UTC),
        ),
    )
    await db.commit()

    logger.warning("Restore database selesai dari %s", filename)

    return {"filename": filename, "status": "SUCCESS"}


async def list_backup_logs(
    db: AsyncSession,
    *,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[BackupLog], int]:
    """Riwayat backup/restore dengan paginasi."""
    from sqlalchemy import func, select

    total = int((await db.execute(select(func.count()).select_from(BackupLog))).scalar_one())

    items = list(
        (
            await db.execute(
                select(BackupLog)
                .order_by(BackupLog.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size),
            )
        )
        .scalars()
        .all(),
    )

    return items, total


def prune_old_backups(*, retention_days: int | None = None) -> int:
    """Hapus file backup lebih tua dari batas retensi. Kembalikan jumlah terhapus."""
    days = retention_days or settings.backup_retention_days
    cutoff = datetime.now(UTC).timestamp() - days * 86400
    removed = 0

    for file_path in _backup_directory().glob("*.zip.enc"):
        if file_path.stat().st_mtime < cutoff:
            try:
                file_path.unlink()
                removed += 1
            except OSError:
                logger.exception("Gagal menghapus backup lama: %s", file_path)

    return removed


def ensure_backup_tooling() -> None:
    """Pastikan `pg_dump` tersedia (dicek saat startup/opsional)."""
    if shutil.which(settings.pg_dump_path) is None:
        logger.warning(
            "`%s` tidak ditemukan; fitur backup tidak akan berfungsi.",
            settings.pg_dump_path,
        )
