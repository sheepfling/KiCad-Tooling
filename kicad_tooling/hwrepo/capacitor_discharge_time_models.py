"""Reviewed passive capacitor discharge requirements."""

from pydantic import model_validator

from .capacitor_discharge_path_models import CapacitorDischargeResistor
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorDischargeTime(StrictModel):
    """Worst-case ideal RC discharge between positive voltage thresholds."""

    maximum_effective_capacitance_f: ElectricalPositive
    maximum_discharge_resistance_ohm: ElectricalPositive
    maximum_initial_voltage_v: ElectricalPositive
    target_voltage_v: ElectricalPositive
    allowable_duration_s: ElectricalPositive
    capacitance_basis: NonEmptyText
    resistance_basis: NonEmptyText
    voltage_basis: NonEmptyText
    duration_basis: NonEmptyText
    resistor: CapacitorDischargeResistor | None = None

    @model_validator(mode="after")
    def descending_voltage(self) -> "CapacitorDischargeTime":
        if self.maximum_initial_voltage_v <= self.target_voltage_v:
            raise ValueError("Discharge initial voltage must exceed target voltage")
        return self
