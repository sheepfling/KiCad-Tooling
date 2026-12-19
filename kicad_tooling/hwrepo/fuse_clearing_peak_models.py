"""Reviewed peak let-through current for a fuse clearing range."""

from pydantic import Field, model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseClearingPeakInterval(StrictModel):
    """Reviewed peak let-through over a closed prospective-current interval."""

    minimum_current_a: ElectricalPositive
    maximum_current_a: ElectricalPositive
    maximum_peak_current_a: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_interval(self) -> "FuseClearingPeakInterval":
        if self.minimum_current_a > self.maximum_current_a:
            raise ValueError("Peak interval current bounds must be ordered")
        return self


class FuseClearingPeak(StrictModel):
    """A peak current upper bound over the parent clearing-bound range."""

    maximum_peak_current_a: ElectricalPositive
    basis: NonEmptyText
    conditions_basis: NonEmptyText
    intervals: tuple[FuseClearingPeakInterval, ...] = Field(default=(), exclude_if=lambda v: not v)
