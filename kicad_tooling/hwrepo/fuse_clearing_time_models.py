"""Reviewed fuse clearing-time and protected-circuit time limits."""

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseClearingTimeInterval(StrictModel):
    """Reviewed upper total-clearing time over a closed current interval."""

    minimum_current_a: ElectricalPositive
    maximum_current_a: ElectricalPositive
    maximum_total_clearing_time_s: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_interval(self) -> "FuseClearingTimeInterval":
        if self.minimum_current_a > self.maximum_current_a:
            raise ValueError("Clearing time interval bounds must be ordered")
        return self


class FuseClearingTime(StrictModel):
    """A maximum total clearing time valid over a reviewed fault range."""

    minimum_fault_current_a: ElectricalPositive
    maximum_fault_current_a: ElectricalPositive
    curve_minimum_current_a: ElectricalPositive
    curve_maximum_current_a: ElectricalPositive
    maximum_total_clearing_time_s: ElectricalPositive
    allowable_fault_duration_s: ElectricalPositive
    fault_basis: NonEmptyText
    curve_basis: NonEmptyText
    withstand_basis: NonEmptyText
    curve_intervals: tuple[FuseClearingTimeInterval, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def ordered_ranges(self) -> "FuseClearingTime":
        if self.minimum_fault_current_a > self.maximum_fault_current_a:
            raise ValueError("Fault-current bounds must be ordered")
        if self.curve_minimum_current_a > self.curve_maximum_current_a:
            raise ValueError("Fuse curve current bounds must be ordered")
        return self
