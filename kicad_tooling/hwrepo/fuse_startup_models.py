"""Reviewed non-opening pulse envelope for a fuse."""

from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseStartupPulse(StrictModel):
    """A matched pulse-shape and temperature scope for minimum pre-arcing I²t."""

    maximum_pulse_a2s: ElectricalPositive
    minimum_pre_arcing_a2s: ElectricalPositive
    maximum_pulse_duration_s: ElectricalPositive
    rated_pulse_duration_s: ElectricalPositive
    stress_basis: NonEmptyText
    rating_basis: NonEmptyText
    matching_conditions_basis: NonEmptyText
