"""Skema umum: respons paginasi & pesan."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationMeta(BaseModel):
    """Metadata paginasi standar (dipakai seluruh tabel data)."""

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_prev: bool

    @classmethod
    def build(cls, *, page: int, page_size: int, total: int) -> PaginationMeta:
        total_pages = (total + page_size - 1) // page_size if page_size else 0

        return cls(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
            has_next=page < total_pages,
            has_prev=page > 1,
        )


class PaginatedResponse(BaseModel, Generic[T]):  # noqa: UP046 - kompatibel Pydantic generik
    """Amplop respons untuk data terpaginasi."""

    items: list[T]
    meta: PaginationMeta


class MessageResponse(BaseModel):
    """Respons pesan sederhana."""

    message: str


class HealthResponse(BaseModel):
    """Payload health-check."""

    status: str
    app: str
    version: str
    build: str
    environment: str
    timestamp: str
