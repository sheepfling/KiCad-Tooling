"""Reviewed persistent injection into a passive discharge node."""

from .model_primitives import NonEmptyText, NonNegativeMeasure, StrictModel


class CapacitorDischargeInjection(StrictModel):
    """Maximum simultaneous current entering the discharging capacitor."""

    maximum_current_a: NonNegativeMeasure
    basis: NonEmptyText
