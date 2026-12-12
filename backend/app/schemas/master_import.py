"""Skema ringkasan import master data."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ImportRowError(BaseModel):
    """Satu kesalahan baris saat import."""

    row: int
    column: str
    message: str


class ImportSummaryResponse(BaseModel):
    """Ringkasan hasil import master data."""

    module: str
    label: str
    total_rows: int
    created: int
    updated: int
    skipped: int
    errors: list[ImportRowError] = Field(default_factory=list)
