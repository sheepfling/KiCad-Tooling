"""Project-owned temperature capture and limit contracts."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Literal

from pydantic import Field, model_validator

from .measured_channel_evidence import RequirementState
from .measured_source_freshness_models import (
    MeasuredSourceFreshnessRecord,
    validate_source_freshness_projection,
)
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class TemperatureCapture(StrictModel):
    schema_version: Literal["1"] = "1"
    kind: NonEmptyText = "temperature_envelope"
    project_id: Identifier
    test_id: Identifier
    source_csv: RepositoryPath
    source_sha256: Digest
    channel: NonEmptyText
    unit: NonEmptyText
    conditions: Mapping[Identifier, NonEmptyText] = Field(min_length=1)
    captured_at: NonEmptyText
    instrument: NonEmptyText
    recorded_origin: Literal["bench", "field", "unknown"] = "unknown"


class TemperatureLimit(StrictModel):
    minimum_deg_c: Decimal | None = None
    maximum_deg_c: Decimal | None = None

    @model_validator(mode="after")
    def finite_ordered(self) -> TemperatureLimit:
        if self.minimum_deg_c is None and self.maximum_deg_c is None:
            raise ValueError("Temperature limit needs a minimum or maximum")
        if any(
            value is not None and not value.is_finite()
            for value in (self.minimum_deg_c, self.maximum_deg_c)
        ):
            raise ValueError("Temperature limits must be finite")
        if (
            self.minimum_deg_c is not None
            and self.maximum_deg_c is not None
            and self.minimum_deg_c > self.maximum_deg_c
        ):
            raise ValueError("Temperature minimum exceeds maximum")
        return self


class TemperatureRequirement(StrictModel):
    schema_version: Literal["1"] = "1"
    kind: NonEmptyText = "temperature_envelope"
    project_id: Identifier
    test_id: Identifier
    channel: NonEmptyText
    unit: NonEmptyText
    conditions: Mapping[Identifier, NonEmptyText] = Field(min_length=1)
    limit: TemperatureLimit | None = None
    basis: NonEmptyText


class TemperatureViolation(StrictModel):
    sample_index: int = Field(ge=0)
    time_seconds: Decimal
    temperature_deg_c: Decimal


class ThermalReviewReport(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    lane: Literal["THERMAL_REVIEW"] = "THERMAL_REVIEW"
    build_authorized: Literal[False] = False
    status: Literal[
        "PASS",
        "FAIL",
        "NO_LIMIT",
        "UNIT_MISMATCH",
        "CONDITION_MISMATCH",
        "STALE",
        "UNSUPPORTED",
    ]
    project_id: Identifier
    measured_receipt: RepositoryPath
    measured_receipt_sha256: Digest
    capture_path: RepositoryPath
    capture_sha256: Digest
    requirement_path: RepositoryPath | None = None
    requirement_sha256: Digest | None = None
    requirement_state: RequirementState
    capture: TemperatureCapture
    requirement: TemperatureRequirement | None = None
    source_current: bool
    source_freshness: MeasuredSourceFreshnessRecord | None = None
    source_sha256: Digest
    samples: int = 0
    measured_unit: NonEmptyText | None = None
    observed_min_deg_c: Decimal | None = None
    observed_max_deg_c: Decimal | None = None
    violation_count: int = 0
    first_violation: TemperatureViolation | None = None
    issues: tuple[str, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_source_freshness(self) -> ThermalReviewReport:
        validate_source_freshness_projection(
            self.source_current,
            self.source_sha256,
            self.capture.source_csv,
            self.source_freshness,
            required=self.schema_version == "2",
        )
        return self

    @model_validator(mode="after")
    def freeze_artifact_inventory(self) -> ThermalReviewReport:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self

    @property
    def source_freshness_label(self) -> str:
        """Show legacy unknown detail without reconstructing a missing state."""
        if self.source_freshness is not None:
            return self.source_freshness.status.value
        return "CURRENT" if self.source_current else "UNKNOWN (legacy detail unavailable)"
