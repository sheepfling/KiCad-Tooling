"""Reviewed single-transient voltage limits for an exact component."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class ComponentVoltageTransient(StrictModel):
    """One rectangular transient envelope and its applicable rated duration."""

    maximum_voltage_v: NonNegativeMeasure
    duration_s: ElectricalPositive
    allowable_voltage_v: ElectricalPositive
    rated_duration_s: ElectricalPositive
    stress_basis: NonEmptyText
    rating_basis: NonEmptyText
    repetition_period_s: ElectricalPositive | None = None
    repetition_basis: NonEmptyText | None = None
    rated_minimum_repetition_period_s: ElectricalPositive | None = None

    @model_validator(mode="after")
    def valid_repetition(self) -> "ComponentVoltageTransient":
        if (self.repetition_period_s is None) != (self.repetition_basis is None):
            raise ValueError("Transient repetition requires a period and basis")
        if self.repetition_period_s is not None and self.duration_s > self.repetition_period_s:
            raise ValueError("Transient duration cannot exceed its repetition period")
        if (self.repetition_period_s is None) != (self.rated_minimum_repetition_period_s is None):
            raise ValueError("Repetitive transients require a rated minimum repetition period")
        if (
            self.rated_minimum_repetition_period_s is not None
            and self.rated_duration_s > self.rated_minimum_repetition_period_s
        ):
            raise ValueError("Rated duration cannot exceed the rated minimum repetition period")
        return self
