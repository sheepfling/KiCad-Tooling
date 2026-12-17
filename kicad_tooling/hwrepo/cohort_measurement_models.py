"""Reviewed, privacy-minimal cohort measurement records."""

from typing import Literal

from pydantic import Field, model_validator

from .cohort_measurement_identity import CohortRunIdentity
from .model_primitives import Digest, Identifier, NonEmptyText, NonNegativeMeasure, StrictModel

Applicability = Literal["supported", "incomplete", "unsupported", "DNP"]
Disposition = Literal[
    "actionable_policy_gap",
    "documented_no_action",
    "baseline_duplicate",
    "unresolved",
    "supported_non_finding",
]
Outcome = Literal["prompt", "quiet", "unavailable"]


class CohortUnit(StrictModel):
    """One independently scoped evaluation unit, with optional paired timing."""

    id: Identifier
    applicability: Applicability
    baseline: Outcome
    candidate: Outcome
    disposition: Disposition | None = None
    baseline_minutes: NonNegativeMeasure | None = None
    assisted_minutes: NonNegativeMeasure | None = None

    @model_validator(mode="after")
    def consistent_disposition(self) -> "CohortUnit":
        if self.applicability == "supported":
            if self.candidate == "unavailable" or self.baseline == "unavailable":
                raise ValueError("Supported units require both observed outcomes")
            if self.candidate == "quiet" and self.disposition not in {
                None,
                "supported_non_finding",
            }:
                raise ValueError("Quiet units cannot have a prompted disposition")
            if self.candidate == "prompt" and self.disposition == "supported_non_finding":
                raise ValueError("Prompted units cannot be supported non-findings")
            if self.disposition == "baseline_duplicate" and self.baseline != "prompt":
                raise ValueError("A baseline duplicate requires a baseline prompt")
            if self.disposition == "actionable_policy_gap" and self.baseline == "prompt":
                raise ValueError("An incremental policy gap cannot duplicate a baseline prompt")
        elif self.disposition is not None or self.candidate != "unavailable":
            raise ValueError(
                "Unsupported units cannot carry supported candidate outcomes or dispositions"
            )
        if (self.baseline_minutes is None) != (self.assisted_minutes is None):
            raise ValueError("Review timing requires both baseline and assisted minutes")
        if self.baseline_minutes is not None and self.applicability != "supported":
            raise ValueError("Review timing requires a supported unit")
        return self


class CohortMutation(StrictModel):
    """One tooling-owned seeded fault or valid control, recorded separately."""

    id: Identifier
    case: Literal["fault", "control"]
    expected: Literal["prompt", "quiet"]
    observed: Literal["prompt", "quiet", "unavailable"]
    baseline_observed: Literal["prompt", "quiet", "unavailable"] | None = None

    @model_validator(mode="after")
    def expected_case(self) -> "CohortMutation":
        if self.expected != ("prompt" if self.case == "fault" else "quiet"):
            raise ValueError("Faults must expect a prompt and controls must expect quiet")
        return self


class CohortMeasurement(StrictModel):
    """Frozen measurement identity and reviewed rows, without private paths or names."""

    schema_version: Literal["1"] = "1"
    measurement_id: Identifier
    baseline_revision: NonEmptyText
    candidate_revision: NonEmptyText
    permission_basis: NonEmptyText
    evidence_sha256: Digest
    run_identity: CohortRunIdentity | None = None
    units: tuple[CohortUnit, ...] = Field(default=())
    mutations: tuple[CohortMutation, ...] = Field(default=())

    @model_validator(mode="after")
    def unique_units(self) -> "CohortMeasurement":
        if self.run_identity is not None and (
            self.baseline_revision != self.run_identity.baseline_commit
            or self.candidate_revision != self.run_identity.candidate_commit
        ):
            raise ValueError("Measurement revisions must match the recorded run identity")
        for rows in (self.units, self.mutations):
            if len({row.id for row in rows}) != len(rows):
                raise ValueError("Measurement row IDs must be unique within each evidence class")
        return self
