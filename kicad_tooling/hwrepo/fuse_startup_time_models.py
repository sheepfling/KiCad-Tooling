"""Reviewed minimum pre-arcing times for startup current screening."""

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class FuseStartupTimeInterval(StrictModel):
    """Lower pre-arcing time over a closed current interval."""

    minimum_current_a: NonNegativeMeasure
    maximum_current_a: ElectricalPositive
    minimum_pre_arcing_time_s: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_interval(self) -> "FuseStartupTimeInterval":
        if self.minimum_current_a > self.maximum_current_a:
            raise ValueError("Startup time interval bounds must be ordered")
        return self


class FuseStartupTimeCurve(StrictModel):
    """Reviewed current envelope and minimum melting-time intervals."""

    maximum_current_a: ElectricalPositive
    current_basis: NonEmptyText
    matching_conditions_basis: NonEmptyText
    intervals: Annotated[tuple[FuseStartupTimeInterval, ...], Field(min_length=1)]
