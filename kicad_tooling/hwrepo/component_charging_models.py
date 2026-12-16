"""Reviewed linear-ramp capacitor charging envelope."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class CapacitorChargingEnvelope(StrictModel):
    """Source-current budget for a declared linear capacitor voltage ramp."""

    maximum_capacitance_f: ElectricalPositive
    voltage_change_v: ElectricalPositive
    minimum_ramp_s: ElectricalPositive
    concurrent_load_a: NonNegativeMeasure
    allowable_source_current_a: ElectricalPositive
    capacitance_basis: NonEmptyText
    ramp_basis: NonEmptyText
    source_current_basis: NonEmptyText


class CapacitorHoldUpEnvelope(StrictModel):
    """Reviewed constant-current discharge between two voltage thresholds."""

    minimum_effective_capacitance_f: ElectricalPositive
    minimum_initial_voltage_v: ElectricalPositive
    minimum_final_voltage_v: NonNegativeMeasure
    maximum_load_current_a: ElectricalPositive
    required_duration_s: ElectricalPositive
    capacitance_basis: NonEmptyText
    load_basis: NonEmptyText
    voltage_basis: NonEmptyText

    @model_validator(mode="after")
    def descending_voltage(self) -> "CapacitorHoldUpEnvelope":
        if self.minimum_initial_voltage_v <= self.minimum_final_voltage_v:
            raise ValueError("Hold-up initial voltage must exceed the final voltage")
        return self
