"""Reviewed non-opening pulse envelope for a fuse."""

from pydantic import Field

from .fuse_startup_burst_models import FuseStartupBurst
from .fuse_startup_time_models import FuseStartupTimeCurve
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseStartupCurrentEnvelope(StrictModel):
    """Conservative rectangular current envelope for one startup pulse."""

    maximum_current_a: ElectricalPositive
    maximum_duration_s: ElectricalPositive
    basis: NonEmptyText


class FuseStartupRecoveryScope(StrictModel):
    """Reviewed start-to-start period and the rating's required off-time."""

    minimum_operating_period_s: ElectricalPositive
    rated_minimum_recovery_period_s: ElectricalPositive
    basis: NonEmptyText


class FuseStartupPulse(StrictModel):
    """A matched pulse-shape and temperature scope for minimum pre-arcing I²t."""

    maximum_pulse_a2s: ElectricalPositive
    minimum_pre_arcing_a2s: ElectricalPositive
    maximum_pulse_duration_s: ElectricalPositive
    rated_pulse_duration_s: ElectricalPositive
    stress_basis: NonEmptyText
    rating_basis: NonEmptyText
    matching_conditions_basis: NonEmptyText
    current_envelope: FuseStartupCurrentEnvelope | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    recovery_scope: FuseStartupRecoveryScope | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    time_curve: FuseStartupTimeCurve | None = Field(default=None, exclude_if=lambda v: v is None)
    burst: FuseStartupBurst | None = Field(default=None, exclude_if=lambda v: v is None)
