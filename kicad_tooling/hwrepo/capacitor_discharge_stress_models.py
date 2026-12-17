"""Reviewed pulse allowances for a mapped capacitor discharge resistor."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorDischargeStress(StrictModel):
    """Minimum resistance and independently reviewed pulse allowances."""

    minimum_resistance_ohm: ElectricalPositive
    allowable_peak_power_w: ElectricalPositive
    allowable_pulse_energy_j: ElectricalPositive
    resistance_basis: NonEmptyText
    power_basis: NonEmptyText
    energy_basis: NonEmptyText
    allowable_peak_current_a: ElectricalPositive | None = None
    current_basis: NonEmptyText | None = None
    allowable_peak_voltage_v: ElectricalPositive | None = None
    voltage_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def current_requires_basis(self) -> "CapacitorDischargeStress":
        if (self.allowable_peak_current_a is None) != (self.current_basis is None):
            raise ValueError("Peak current allowance requires a basis")
        if (self.allowable_peak_voltage_v is None) != (self.voltage_basis is None):
            raise ValueError("Peak voltage allowance requires a basis")
        return self
