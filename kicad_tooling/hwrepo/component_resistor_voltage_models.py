"""Reviewed resistor voltage and resistance bounds at operating conditions."""

from pydantic import model_validator

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class ComponentResistorVoltage(StrictModel):
    maximum_rms_voltage_v: NonNegativeMeasure
    maximum_peak_voltage_v: NonNegativeMeasure
    minimum_resistance_ohm: ElectricalPositive
    allowable_peak_working_voltage_v: ElectricalPositive
    voltage_basis: NonEmptyText
    resistance_basis: NonEmptyText
    rating_basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_voltage_bounds(self) -> "ComponentResistorVoltage":
        if self.maximum_peak_voltage_v < self.maximum_rms_voltage_v:
            raise ValueError("Peak voltage cannot be below RMS voltage")
        return self
