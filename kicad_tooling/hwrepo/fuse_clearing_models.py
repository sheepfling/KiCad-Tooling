"""Reviewed fuse total-clearing and protected-element withstand bounds."""

from pydantic import model_validator

from .fuse_clearing_peak_models import FuseClearingPeak
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseConductorWithstand(StrictModel):
    """Reviewed adiabatic conductor inputs in compatible SI-derived units."""

    minimum_cross_section_mm2: ElectricalPositive
    minimum_k_a_sqrt_s_per_mm2: ElectricalPositive
    basis: NonEmptyText


class FuseClearingCurveInterval(StrictModel):
    """Reviewed upper total-clearing energy over a closed current interval."""

    minimum_current_a: ElectricalPositive
    maximum_current_a: ElectricalPositive
    maximum_total_clearing_a2s: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_interval(self) -> "FuseClearingCurveInterval":
        if self.minimum_current_a > self.maximum_current_a:
            raise ValueError("Clearing curve interval bounds must be ordered")
        return self


class FuseClearingCoordination(StrictModel):
    """A total-clearing I²t upper bound valid across a declared fault range."""

    minimum_fault_current_a: ElectricalPositive
    maximum_fault_current_a: ElectricalPositive
    clearing_bound_minimum_current_a: ElectricalPositive
    clearing_bound_maximum_current_a: ElectricalPositive
    maximum_total_clearing_a2s: ElectricalPositive
    minimum_withstand_a2s: ElectricalPositive
    fault_basis: NonEmptyText
    clearing_basis: NonEmptyText
    withstand_basis: NonEmptyText
    conductor_withstand: FuseConductorWithstand | None = None
    curve_intervals: tuple[FuseClearingCurveInterval, ...] = ()
    peak: FuseClearingPeak | None = None

    @model_validator(mode="after")
    def ordered_ranges(self) -> "FuseClearingCoordination":
        if self.minimum_fault_current_a > self.maximum_fault_current_a:
            raise ValueError("Fault-current bounds must be ordered")
        if self.clearing_bound_minimum_current_a > self.clearing_bound_maximum_current_a:
            raise ValueError("Clearing-bound current range must be ordered")
        return self
