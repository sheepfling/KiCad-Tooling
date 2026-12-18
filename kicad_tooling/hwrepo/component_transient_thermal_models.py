"""Reviewed single-pulse transient thermal impedance bounds."""

from .component_power_derating_models import TemperatureC
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class ComponentTransientThermal(StrictModel):
    """An upper impedance bound for the stated rectangular pulse duration."""

    initial_component_temperature_c: TemperatureC
    maximum_component_temperature_c: TemperatureC
    maximum_pulse_power_w: NonNegativeMeasure
    maximum_pulse_duration_s: ElectricalPositive
    impedance_valid_duration_s: ElectricalPositive
    maximum_thermal_impedance_c_per_w: ElectricalPositive
    pulse_basis: NonEmptyText
    impedance_basis: NonEmptyText
    initial_temperature_basis: NonEmptyText
