"""Typed source rows for saved mapped power-sequence findings."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .model_primitives import Digest, NonEmptyText, NonNegativeCount, Reference, StrictModel
from .power_sequence_models import (
    PowerSequenceEnableControl,
    PowerSequenceMap,
    power_sequence_map_sha256,
)


class PowerSequenceMismatchReportSource(StrictModel):
    """Observed mismatch facts required to replay one mapped stage finding."""

    kind: Literal["mismatch"]
    stage_id: NonEmptyText
    stage_basis: NonEmptyText
    enable_control: PowerSequenceEnableControl
    expected_endpoints: tuple[NonEmptyText, ...]
    output_pin: Reference
    output_net: NonEmptyText
    issues: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]


class PowerSequenceObservedCycleReportSource(StrictModel):
    """Exact native output-to-enable cycle observation."""

    stage_ids: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    edges: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]


class PowerSequenceCycleReportSource(StrictModel):
    """Declared and observed cycle facts required to replay a cycle finding."""

    kind: Literal["cycle"]
    declared_dependency_cycle: bool
    observed_cycles: tuple[PowerSequenceObservedCycleReportSource, ...] = ()

    @model_validator(mode="after")
    def cycle_source_is_positive(self) -> PowerSequenceCycleReportSource:
        if not self.declared_dependency_cycle and not self.observed_cycles:
            raise ValueError("Power-sequence cycle source rows need an observed cycle")
        return self


PowerSequenceCandidateReportSource: TypeAlias = Annotated[
    PowerSequenceMismatchReportSource | PowerSequenceCycleReportSource,
    Field(discriminator="kind"),
]


class PowerSequenceCandidateReportSourceScan(StrictModel):
    """One authored sequence map and its exact candidate observations."""

    sequence_map: PowerSequenceMap
    map_sha256: Digest
    netlist_sha256: Digest | None
    requirement_count: Annotated[NonNegativeCount, Field(gt=0)]
    candidates: tuple[PowerSequenceCandidateReportSource, ...]

    @model_validator(mode="after")
    def source_identity_matches_map(self) -> PowerSequenceCandidateReportSourceScan:
        if power_sequence_map_sha256(self.sequence_map) != self.map_sha256:
            raise ValueError("Power-sequence source map must match its retained digest")
        expected_count = len(self.sequence_map.stages) + len(self.sequence_map.dependencies)
        if self.requirement_count != expected_count:
            raise ValueError("Power-sequence source scope must match authored requirements")
        return self
