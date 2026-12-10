"""Typed run metadata for retained diagnostic and verification receipts."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import ConfigDict, field_serializer, field_validator

from .model_primitives import NonEmptyText, NonNegativeMeasure, StrictModel


class DiagnosticJournalMetadata(StrictModel):
    """Versioned metadata shared by receipt-producing operations."""

    model_config = ConfigDict(frozen=False)

    schema_version: Literal["1"] = "1"
    project_id: str
    root: Path
    started_utc: datetime
    python: NonEmptyText
    executable: NonEmptyText
    platform: NonEmptyText
    status: NonEmptyText = "RUNNING"
    elapsed_seconds: NonNegativeMeasure | None = None

    @field_validator("root")
    @classmethod
    def require_absolute_root(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("Diagnostic receipt root must be absolute")
        return value

    @field_validator("started_utc")
    @classmethod
    def require_utc_start_time(cls, value: datetime) -> datetime:
        if value.utcoffset() != timedelta(0):
            raise ValueError("Diagnostic receipt start time must be UTC")
        return value

    @field_serializer("started_utc")
    def serialize_started_utc(self, value: datetime) -> str:
        """Preserve the established ISO timestamp with its explicit UTC offset."""
        return value.isoformat()
