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
    minimum_repetition_period_s: ElectricalPositive | None = None
    allowable_average_power_w: ElectricalPositive | None = None
    repetition_basis: NonEmptyText | None = None
    average_power_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def optional_limits_require_basis(self) -> "CapacitorDischargeStress":
        if (self.allowable_peak_current_a is None) != (self.current_basis is None):
            raise ValueError("Peak current allowance requires a basis")
        if (self.allowable_peak_voltage_v is None) != (self.voltage_basis is None):
            raise ValueError("Peak voltage allowance requires a basis")
        repetition = (
            self.minimum_repetition_period_s,
            self.allowable_average_power_w,
            self.repetition_basis,
            self.average_power_basis,
        )
        if any(value is not None for value in repetition) and any(
            value is None for value in repetition
        ):
            raise ValueError("Average discharge power requires period, allowance and both bases")
        return self
