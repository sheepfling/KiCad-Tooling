"""Reviewed peak resistor limits with persistent discharge-node injection."""

from .capacitor_peak_stress_models import CapacitorPathPeakStress
from .model_primitives import ElectricalPositive, NonEmptyText


class CapacitorInjectedDischargeStress(CapacitorPathPeakStress):
    minimum_resistance_ohm: ElectricalPositive
    resistance_basis: NonEmptyText
