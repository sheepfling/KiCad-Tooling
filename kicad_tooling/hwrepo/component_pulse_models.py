"""Reviewed rectangular-pulse limits for an exact component."""

from __future__ import annotations

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class ComponentPulseBudget(StrictModel):
    """An independently reviewed peak-power and pulse-energy allowance."""

    maximum_pulse_power_w: ElectricalPositive
    maximum_pulse_duration_s: ElectricalPositive
    allowable_pulse_power_w: ElectricalPositive
    allowable_pulse_energy_j: ElectricalPositive
    rated_pulse_duration_s: ElectricalPositive
    rating_basis: NonEmptyText
    pulse_basis: NonEmptyText
    minimum_repetition_period_s: ElectricalPositive | None = None
    repetition_basis: NonEmptyText | None = None
    rated_minimum_repetition_period_s: ElectricalPositive | None = None

    @model_validator(mode="after")
    def valid_repetition(self) -> ComponentPulseBudget:
        if (self.minimum_repetition_period_s is None) != (self.repetition_basis is None):
            raise ValueError("Pulse repetition requires a minimum period and basis")
        if (
            self.rated_minimum_repetition_period_s is not None
            and self.minimum_repetition_period_s is None
        ):
            raise ValueError("Rated repetition requires an operating repetition period")
        if (
            self.rated_minimum_repetition_period_s is not None
            and self.rated_pulse_duration_s > self.rated_minimum_repetition_period_s
        ):
            raise ValueError("Rated pulse duration cannot exceed the rated minimum period")
        if (
            self.minimum_repetition_period_s is not None
            and self.maximum_pulse_duration_s > self.minimum_repetition_period_s
        ):
            raise ValueError("Pulse duration cannot exceed the minimum repetition period")
        return self
