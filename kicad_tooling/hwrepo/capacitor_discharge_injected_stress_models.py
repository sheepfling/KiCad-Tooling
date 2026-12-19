"""Reviewed peak resistor limits with persistent discharge-node injection."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorInjectedDischargeStress(StrictModel):
    minimum_resistance_ohm: ElectricalPositive
    resistance_basis: NonEmptyText
    maximum_peak_power_w: ElectricalPositive
    power_basis: NonEmptyText
    maximum_peak_current_a: ElectricalPositive | None = None
    current_basis: NonEmptyText | None = None
    maximum_peak_voltage_v: ElectricalPositive | None = None
    voltage_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def require_matching_bases(self) -> "CapacitorInjectedDischargeStress":
        if (self.maximum_peak_current_a is None) != (self.current_basis is None):
            raise ValueError("Peak current allowance requires its reviewed basis")
        if (self.maximum_peak_voltage_v is None) != (self.voltage_basis is None):
            raise ValueError("Peak voltage allowance requires its reviewed basis")
        return self
