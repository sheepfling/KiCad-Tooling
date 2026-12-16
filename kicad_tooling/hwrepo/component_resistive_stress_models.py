"""Reviewed bounds for a component's resistive DC or RMS dissipation."""

from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class ComponentResistiveStress(StrictModel):
    """Independent upper bounds for current and resistance at operating conditions."""

    maximum_current_a_rms: NonNegativeMeasure
    maximum_resistance_ohm: ElectricalPositive
    current_basis: NonEmptyText
    resistance_basis: NonEmptyText
