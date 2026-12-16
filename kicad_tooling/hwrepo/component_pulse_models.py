"""Reviewed rectangular-pulse limits for an exact component."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class ComponentPulseBudget(StrictModel):
    """An independently reviewed peak-power and pulse-energy allowance."""

    maximum_pulse_power_w: ElectricalPositive
    maximum_pulse_duration_s: ElectricalPositive
    allowable_pulse_power_w: ElectricalPositive
    allowable_pulse_energy_j: ElectricalPositive
    rated_pulse_duration_s: ElectricalPositive
    rating_basis: NonEmptyText
    pulse_basis: NonEmptyText
