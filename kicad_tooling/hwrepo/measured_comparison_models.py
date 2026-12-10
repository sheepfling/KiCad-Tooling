"""Typed evidence for a selected pair of measured time-series receipts."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .measured_source_freshness_models import (
    MeasuredSourceFreshnessRecord,
    MeasuredSourceFreshnessStatus,
    validate_source_freshness_projection,
)
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .physical_voltage_models import (
    RequirementState,
    VoltageCapture,
    VoltageRequirement,
    VoltageViolation,
)
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class MeasuredRunIdentity(StrictModel):
    receipt: RepositoryPath
    receipt_sha256: Digest
    source: RepositoryPath
    source_sha256: Digest
    source_state: MeasuredSourceFreshnessStatus
    observed_source_sha256: Digest | None = None
    source_freshness: MeasuredSourceFreshnessRecord | None = None
    channel: NonEmptyText
    unit: NonEmptyText
    samples: int
    first_time_seconds: str
    last_time_seconds: str

    @model_validator(mode="after")
    def validate_source_freshness(self) -> MeasuredRunIdentity:
        freshness = self.source_freshness
        if freshness is not None and (
            self.source != freshness.path
            or self.source_sha256 != freshness.expected_sha256
            or self.source_state != freshness.status
            or self.observed_source_sha256 != freshness.observed_sha256
        ):
            raise ValueError("Measured-run identity differs from typed source freshness")
        return self


class MeasuredVoltageRunReview(StrictModel):
    """One run's exact saved voltage-envelope result in a measured comparison."""

    status: Literal[
        "PASS", "FAIL", "NO_LIMIT", "UNIT_MISMATCH", "CONDITION_MISMATCH", "STALE", "UNSUPPORTED"
    ]
    capture_path: RepositoryPath
    capture_sha256: Digest
    capture: VoltageCapture
    source_current: bool
    source_freshness: MeasuredSourceFreshnessRecord | None = None
    source_sha256: Digest
    samples: Annotated[int, Field(ge=0)]
    measured_unit: NonEmptyText | None = None
    observed_min: Decimal | None = None
    observed_max: Decimal | None = None
    violation_count: Annotated[int, Field(ge=0)] = 0
    first_violation: VoltageViolation | None = None
    issues: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_source_freshness(self) -> MeasuredVoltageRunReview:
        validate_source_freshness_projection(
            self.source_current,
            self.source_sha256,
            self.capture.source_csv,
            self.source_freshness,
            required=False,
        )
        return self

    @property
    def source_freshness_label(self) -> str:
        """Keep legacy receipts readable without guessing their lost source state."""
        if self.source_freshness is not None:
            return self.source_freshness.status.value
        return "CURRENT" if self.source_current else "UNKNOWN (legacy detail unavailable)"


class MeasuredAcceptanceComparison(StrictModel):
    """Shared authored envelope evaluated only against each run's exact samples."""

    status: Literal["PASS", "FAIL", "REVIEW"]
    requirement_path: RepositoryPath
    requirement_sha256: Digest | None = None
    requirement_state: RequirementState
    requirement: VoltageRequirement | None = None
    scope_match: Literal["MATCH", "MISMATCH", "UNASSESSED"]
    conditions_match: Literal["MATCH", "MISMATCH", "UNASSESSED"]
    baseline: MeasuredVoltageRunReview
    candidate: MeasuredVoltageRunReview

    @model_validator(mode="after")
    def validate_requirement_and_summary(self) -> Self:
        match self.requirement_state:
            case "CURRENT":
                if self.requirement is None or self.requirement_sha256 is None:
                    raise ValueError("CURRENT requirement state requires its digest and model")
            case "MISSING":
                if self.requirement is not None or self.requirement_sha256 is not None:
                    raise ValueError("MISSING requirement cannot carry a digest or model")
            case "INVALID":
                if self.requirement is not None or self.requirement_sha256 is None:
                    raise ValueError("INVALID requirement must retain its digest without a model")
            case "NOT_SELECTED":
                raise ValueError("Measured acceptance requires a selected requirement path")

        if self.requirement is None:
            if self.scope_match != "UNASSESSED" or self.conditions_match != "UNASSESSED":
                raise ValueError(
                    "Unavailable requirement cannot claim assessed scope or conditions"
                )
        elif self.scope_match == "UNASSESSED" or self.conditions_match == "UNASSESSED":
            raise ValueError("Available requirement must record scope and condition comparisons")

        run_statuses = (self.baseline.status, self.candidate.status)
        if (self.requirement is None or self.requirement.limit is None) and any(
            status in {"PASS", "FAIL"} for status in run_statuses
        ):
            raise ValueError("Voltage acceptance requires a current authored limit")
        if run_statuses == ("PASS", "PASS") and (
            self.scope_match != "MATCH" or self.conditions_match != "MATCH"
        ):
            raise ValueError("Passing run results require matching scope and conditions")
        expected_status = (
            "FAIL"
            if "FAIL" in run_statuses
            else "PASS"
            if run_statuses == ("PASS", "PASS")
            else "REVIEW"
        )
        if self.status != expected_status:
            raise ValueError("Aggregate acceptance status must match its per-run results")
        return self


class MeasuredInterpolationReview(StrictModel):
    """Recorded display-only policy and coverage for a resampled difference layer."""

    method: Literal["linear"]
    status: Literal["READY", "NO_OVERLAP", "NO_COMPARABLE_POINTS"]
    plot_status: Literal["READY", "NO_COMPARABLE_POINTS", "TOO_FRAGMENTED"]
    max_gap_seconds: Annotated[Decimal, Field(gt=0)]
    precision_digits: Annotated[int, Field(ge=1)]
    overlap_start_seconds: Decimal | None = None
    overlap_stop_seconds: Decimal | None = None
    grid_points: Annotated[int, Field(ge=0)]
    exact_points: Annotated[int, Field(ge=0)]
    interpolated_points: Annotated[int, Field(ge=0)]
    gap_excluded_points: Annotated[int, Field(ge=0)]
    display_points: Annotated[int, Field(ge=0)] = 0
    csv_path: RepositoryPath
    csv_sha256: Digest


class MeasuredComparisonReport(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    lane: Literal["MEASURED_SERIES_COMPARISON"] = "MEASURED_SERIES_COMPARISON"
    project_id: Identifier
    alignment: Literal["absolute", "elapsed"]
    channel: NonEmptyText
    unit: NonEmptyText
    baseline: MeasuredRunIdentity
    candidate: MeasuredRunIdentity
    source_status: Literal["CURRENT", "HISTORICAL"]
    overlap: Literal["OVERLAP", "DISJOINT"]
    display_points_baseline: int
    display_points_candidate: int
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)
    acceptance: MeasuredAcceptanceComparison | None = None
    interpolation: MeasuredInterpolationReview | None = None

    @model_validator(mode="after")
    def validate_acceptance_freshness(self) -> MeasuredComparisonReport:
        if self.schema_version == "2" and (
            self.baseline.source_freshness is None or self.candidate.source_freshness is None
        ):
            raise ValueError("Schema version 2 requires typed measured-source freshness")
        if (
            self.schema_version == "2"
            and self.acceptance is not None
            and (
                self.acceptance.baseline.source_freshness is None
                or self.acceptance.candidate.source_freshness is None
            )
        ):
            raise ValueError("Schema version 2 voltage acceptance requires typed source freshness")
        if self.acceptance is None:
            return self
        for label, identity, review in (
            ("baseline", self.baseline, self.acceptance.baseline),
            ("candidate", self.candidate, self.acceptance.candidate),
        ):
            if identity.channel != self.channel or review.capture.channel != self.channel:
                raise ValueError(f"{label} acceptance is detached from the compared channel")
            if review.capture.project_id != self.project_id:
                raise ValueError(f"{label} acceptance capture identifies a different project")
            if (
                review.capture.source_csv != identity.source
                or review.capture.source_sha256 != identity.source_sha256
                or review.source_sha256 != identity.source_sha256
            ):
                raise ValueError(f"{label} acceptance is detached from its measured source")
            if review.samples != identity.samples:
                raise ValueError(f"{label} acceptance sample count differs from its selected run")
            if review.source_freshness != identity.source_freshness:
                raise ValueError(f"{label} acceptance freshness differs from its selected run")
            if (
                self.schema_version == "2"
                and self.artifacts_sha256.get(f"{label}-capture.json") != review.capture_sha256
            ):
                raise ValueError(f"{label} capture digest differs from its artifact")
        if self.schema_version == "2":
            requirement_sha256 = self.acceptance.requirement_sha256
            if self.artifacts_sha256.get("requirement.json") != requirement_sha256:
                raise ValueError("Requirement digest differs from its retained artifact")
        return self

    @model_validator(mode="after")
    def freeze_artifact_inventory(self) -> MeasuredComparisonReport:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
