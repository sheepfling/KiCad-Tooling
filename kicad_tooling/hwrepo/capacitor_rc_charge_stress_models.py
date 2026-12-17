"""Reviewed pulse allowances for a mapped capacitor charge resistor."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class CapacitorChargeStress(StrictModel):
    """Limits for the initial power and full-charge energy of an ideal RC path."""

    allowable_peak_power_w: ElectricalPositive
    allowable_pulse_energy_j: ElectricalPositive
    power_basis: NonEmptyText
    energy_basis: NonEmptyText
