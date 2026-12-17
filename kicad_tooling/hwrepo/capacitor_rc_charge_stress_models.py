"""Reviewed pulse allowances for a mapped capacitor charge resistor."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorChargeStress(StrictModel):
    """Limits for the initial power and full-charge energy of an ideal RC path."""

    allowable_peak_power_w: ElectricalPositive
    allowable_pulse_energy_j: ElectricalPositive
    power_basis: NonEmptyText
    energy_basis: NonEmptyText

    allowable_peak_current_a: ElectricalPositive | None = None
    current_basis: NonEmptyText | None = None
    allowable_peak_voltage_v: ElectricalPositive | None = None
    voltage_basis: NonEmptyText | None = None

    minimum_repetition_period_s: ElectricalPositive | None = None
    allowable_average_power_w: ElectricalPositive | None = None
    repetition_basis: NonEmptyText | None = None
    average_power_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def repetition_requires_complete_limits(self) -> "CapacitorChargeStress":
        if (self.allowable_peak_current_a is None) != (self.current_basis is None):
            raise ValueError("Peak charge current allowance requires a basis")
        if (self.allowable_peak_voltage_v is None) != (self.voltage_basis is None):
            raise ValueError("Peak charge voltage allowance requires a basis")
        values = (
            self.minimum_repetition_period_s,
            self.allowable_average_power_w,
            self.repetition_basis,
            self.average_power_basis,
        )
        if any(value is not None for value in values) and any(value is None for value in values):
            raise ValueError("Average charge power requires period, allowance and both bases")
        return self
