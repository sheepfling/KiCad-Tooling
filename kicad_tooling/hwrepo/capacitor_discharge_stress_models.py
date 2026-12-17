"""Reviewed pulse allowances for a mapped capacitor discharge resistor."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorDischargeStress(StrictModel):
    """Minimum resistance and independently reviewed pulse allowances."""

    minimum_resistance_ohm: ElectricalPositive
    allowable_peak_power_w: ElectricalPositive
    allowable_pulse_energy_j: ElectricalPositive
    resistance_basis: NonEmptyText
    power_basis: NonEmptyText
    energy_basis: NonEmptyText
