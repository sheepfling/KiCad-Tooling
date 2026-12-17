"""Reviewed fuse breaking capacity at a specified circuit condition."""

from typing import Literal

from .fuse_bypass_models import FuseBypassScreen
from .fuse_clearing_models import FuseClearingCoordination
from .fuse_clearing_time_models import FuseClearingTime
from .fuse_selectivity_models import FuseSelectivity
from .fuse_startup_models import FuseStartupPulse
from .model_primitives import ElectricalPositive, NonEmptyText, StrictModel


class FuseInterruptingRating(StrictModel):
    """Compare prospective fault current with a source-rated breaking capacity."""

    circuit_kind: Literal["AC", "DC"]
    rated_circuit_kind: Literal["AC", "DC"]
    maximum_circuit_voltage_v: ElectricalPositive
    rated_interrupting_voltage_v: ElectricalPositive
    prospective_fault_current_a: ElectricalPositive
    rated_interrupting_current_a: ElectricalPositive
    fault_basis: NonEmptyText
    rating_basis: NonEmptyText
    conditions_basis: NonEmptyText

    clearing: FuseClearingCoordination | None = None
    startup: FuseStartupPulse | None = None
    clearing_time: FuseClearingTime | None = None
    selectivity: FuseSelectivity | None = None
    bypass: FuseBypassScreen | None = None
