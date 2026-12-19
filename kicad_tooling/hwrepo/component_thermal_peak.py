"""Exact peak temperature for an applicable reviewed thermal impedance."""

from fractions import Fraction

from .component_transient_thermal_models import ComponentTransientThermal
from .rating_utilization import exact_measure


def transient_peak_temperature(thermal: ComponentTransientThermal) -> Fraction:
    """Calculate the peak after the caller establishes impedance scope."""
    impedance = (
        thermal.periodic.maximum_peak_impedance_c_per_w
        if thermal.periodic is not None
        else thermal.maximum_thermal_impedance_c_per_w
    )
    return Fraction(str(thermal.initial_component_temperature_c)) + exact_measure(
        thermal.maximum_pulse_power_w
    ) * exact_measure(impedance)
