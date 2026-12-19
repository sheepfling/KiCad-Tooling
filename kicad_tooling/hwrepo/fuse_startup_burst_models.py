"""Reviewed repetitive startup burst scope for a fuse."""

from typing import Annotated

from pydantic import Field

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseStartupBurst(StrictModel):
    """A matched burst rating valid for the declared pulse train."""

    maximum_pulse_count: Annotated[int, Field(ge=2)]
    maximum_burst_duration_s: ElectricalPositive
    minimum_start_period_s: ElectricalPositive
    rated_maximum_pulse_count: Annotated[int, Field(ge=2)]
    rated_maximum_burst_duration_s: ElectricalPositive
    rated_minimum_start_period_s: ElectricalPositive
    minimum_burst_pre_arcing_a2s: ElectricalPositive
    stress_basis: NonEmptyText
    rating_basis: NonEmptyText
    matching_conditions_basis: NonEmptyText
