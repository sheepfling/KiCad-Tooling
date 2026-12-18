"""Reviewed series-fuse selectivity bounds and upstream identity."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .fuse_clearing_models import FuseClearingCurveInterval
from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    StrictModel,
)


class FusePreArcingInterval(StrictModel):
    """Reviewed lower pre-arcing energy over a closed current interval."""

    minimum_current_a: ElectricalPositive
    maximum_current_a: ElectricalPositive
    minimum_pre_arcing_a2s: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_interval(self) -> "FusePreArcingInterval":
        if self.minimum_current_a > self.maximum_current_a:
            raise ValueError("Pre-arcing interval bounds must be ordered")
        return self


class FuseSelectivity(StrictModel):
    """Compare downstream clearing with upstream pre-arcing over a matched range."""

    upstream_reference: Identifier
    upstream_footprint: NonEmptyText
    upstream_part_id: Identifier
    upstream_pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    upstream_nets: Annotated[tuple[NetName, NetName], Field(min_length=2, max_length=2)]
    upstream_rated_circuit_kind: Literal["AC", "DC"]
    upstream_rated_voltage_v: ElectricalPositive
    upstream_interrupting_current_a: ElectricalPositive
    upstream_rated_maximum_time_constant_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    upstream_time_constant_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    minimum_fault_current_a: ElectricalPositive
    maximum_fault_current_a: ElectricalPositive
    curve_minimum_current_a: ElectricalPositive
    curve_maximum_current_a: ElectricalPositive
    maximum_downstream_total_a2s: ElectricalPositive
    minimum_upstream_pre_arcing_a2s: ElectricalPositive
    path_basis: NonEmptyText
    fault_basis: NonEmptyText
    downstream_curve_basis: NonEmptyText
    upstream_curve_basis: NonEmptyText
    matching_conditions_basis: NonEmptyText
    downstream_intervals: tuple[FuseClearingCurveInterval, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    upstream_intervals: tuple[FusePreArcingInterval, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def valid_upstream_and_ranges(self) -> "FuseSelectivity":
        if (self.upstream_rated_maximum_time_constant_s is None) != (
            self.upstream_time_constant_basis is None
        ):
            raise ValueError("Upstream DC time-constant rating requires a reviewed basis")
        if self.upstream_rated_maximum_time_constant_s is not None and (
            self.upstream_rated_circuit_kind != "DC"
        ):
            raise ValueError("Upstream time-constant rating requires a DC fuse")
        if bool(self.downstream_intervals) != bool(self.upstream_intervals):
            raise ValueError("Selectivity intervals require both downstream and upstream curves")
        if len({p.casefold() for p in self.upstream_pins}) != 2 or any(
            "." not in p or p.rpartition(".")[0].casefold() != self.upstream_reference.casefold()
            for p in self.upstream_pins
        ):
            raise ValueError("Upstream fuse requires two distinct owned pins")
        if self.upstream_nets[0] == self.upstream_nets[1]:
            raise ValueError("Upstream fuse must span distinct nets")
        if self.minimum_fault_current_a > self.maximum_fault_current_a:
            raise ValueError("Fault-current range must be ordered")
        if self.curve_minimum_current_a > self.curve_maximum_current_a:
            raise ValueError("Curve current range must be ordered")
        return self
