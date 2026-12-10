"""Typed freshness state for a captured project-owned measured CSV."""

from __future__ import annotations

from enum import StrEnum
from typing import Self

from pydantic import model_validator

from .model_primitives import Digest, RepositoryPath, StrictModel


class MeasuredSourceFreshnessStatus(StrEnum):
    """Whether current project bytes match, differ from, or cannot be read."""

    CURRENT = "CURRENT"
    CHANGED = "CHANGED"
    MISSING = "MISSING"
    UNAVAILABLE = "UNAVAILABLE"


class MeasuredSourceFreshnessReason(StrEnum):
    """Specific reason a measured source is not current."""

    SOURCE_BYTES_CHANGED = "SOURCE_BYTES_CHANGED"
    SOURCE_FILE_MISSING = "SOURCE_FILE_MISSING"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"


class MeasuredSourceFreshnessRecord(StrictModel):
    """Bind source state, declared path, and expected/observed digest together."""

    status: MeasuredSourceFreshnessStatus
    reason: MeasuredSourceFreshnessReason | None = None
    path: RepositoryPath
    expected_sha256: Digest
    observed_sha256: Digest | None = None

    @model_validator(mode="after")
    def validate_observation(self) -> Self:
        if self.status is MeasuredSourceFreshnessStatus.CURRENT:
            if self.reason is not None or self.observed_sha256 != self.expected_sha256:
                raise ValueError("Current measured source must match its captured digest")
        elif self.status is MeasuredSourceFreshnessStatus.CHANGED:
            if (
                self.reason is not MeasuredSourceFreshnessReason.SOURCE_BYTES_CHANGED
                or self.observed_sha256 is None
                or self.observed_sha256 == self.expected_sha256
            ):
                raise ValueError("Changed measured source must retain a different observed digest")
        elif self.status is MeasuredSourceFreshnessStatus.MISSING:
            if (
                self.reason is not MeasuredSourceFreshnessReason.SOURCE_FILE_MISSING
                or self.observed_sha256 is not None
            ):
                raise ValueError("Missing measured source must not claim observed bytes")
        elif self.status is MeasuredSourceFreshnessStatus.UNAVAILABLE and (
            self.reason is not MeasuredSourceFreshnessReason.SOURCE_UNAVAILABLE
            or self.observed_sha256 is not None
        ):
            raise ValueError("Unavailable measured source must not claim observed bytes")
        return self

    @property
    def is_current(self) -> bool:
        """Compatibility projection for consumers that only need a current check."""
        return self.status is MeasuredSourceFreshnessStatus.CURRENT

    @property
    def message(self) -> str | None:
        """Explain the recorded non-current state without weakening its typed status."""
        if self.reason is MeasuredSourceFreshnessReason.SOURCE_BYTES_CHANGED:
            return f"Project-owned measurement CSV differs from the captured digest: {self.path}"
        if self.reason is MeasuredSourceFreshnessReason.SOURCE_FILE_MISSING:
            return f"Project-owned measurement CSV is missing: {self.path}"
        if self.reason is MeasuredSourceFreshnessReason.SOURCE_UNAVAILABLE:
            return f"Project-owned measurement CSV is unavailable: {self.path}"
        return None


def validate_source_freshness_projection(
    source_current: bool,
    source_sha256: Digest,
    source_path: RepositoryPath,
    source_freshness: MeasuredSourceFreshnessRecord | None,
    *,
    required: bool,
) -> None:
    """Check the legacy boolean and digest against the typed source record."""
    if source_freshness is None:
        if required:
            raise ValueError("Schema version 2 requires typed measured-source freshness")
        return
    if source_current != source_freshness.is_current:
        raise ValueError("Measured-source current flag differs from its typed freshness status")
    if source_sha256 != source_freshness.expected_sha256:
        raise ValueError("Measured-source digest differs from its typed freshness record")
    if source_path != source_freshness.path:
        raise ValueError("Measured-source path differs from its typed freshness record")
