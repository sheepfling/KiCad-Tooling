"""Reviewed fuse breaking capacity at a specified circuit condition."""

from typing import Literal

from pydantic import Field, model_validator

from .fuse_bypass_models import FuseBypassScreen
from .fuse_clearing_models import FuseClearingCoordination
from .fuse_clearing_time_models import FuseClearingTime
from .fuse_selectivity_models import FuseSelectivity
from .fuse_startup_models import FuseStartupPulse
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel


class FuseDcCircuitParameters(StrictModel):
    """Reviewed independent bounds for the fault-loop inductance and resistance."""

    maximum_inductance_h: NonNegativeMeasure
    minimum_resistance_ohm: ElectricalPositive
    basis: NonEmptyText


class FuseDcFaultCurrentBasis(StrictModel):
    """Reviewed Thevenin source bounds for a resistive DC fault loop."""

    maximum_source_voltage_v: ElectricalPositive
    minimum_fault_loop_resistance_ohm: ElectricalPositive
    basis: NonEmptyText
    minimum_source_voltage_v: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    maximum_fault_loop_resistance_ohm: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    minimum_current_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def ordered_source_bounds(self) -> "FuseDcFaultCurrentBasis":
        bounds = (
            self.minimum_source_voltage_v,
            self.maximum_fault_loop_resistance_ohm,
            self.minimum_current_basis,
        )
        if any(v is not None for v in bounds) and any(v is None for v in bounds):
            raise ValueError("Minimum fault current requires both bounds and a basis")
        if (
            self.minimum_source_voltage_v is not None
            and self.minimum_source_voltage_v > self.maximum_source_voltage_v
        ) or (
            self.maximum_fault_loop_resistance_ohm is not None
            and self.maximum_fault_loop_resistance_ohm < self.minimum_fault_loop_resistance_ohm
        ):
            raise ValueError("DC fault source bounds must be ordered")
        return self


class FuseDcTimeConstantScope(StrictModel):
    """Reviewed DC circuit L/R bound and the interrupting rating's tested scope."""

    maximum_circuit_time_constant_s: NonNegativeMeasure
    rated_maximum_time_constant_s: ElectricalPositive
    basis: NonEmptyText
    circuit_parameters: FuseDcCircuitParameters | None = Field(
        default=None, exclude_if=lambda v: v is None
    )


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
    dc_time_constant: FuseDcTimeConstantScope | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    dc_fault_current_basis: FuseDcFaultCurrentBasis | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    clearing: FuseClearingCoordination | None = None
    startup: FuseStartupPulse | None = None
    clearing_time: FuseClearingTime | None = None
    selectivity: FuseSelectivity | None = None
    bypass: FuseBypassScreen | None = None

    @model_validator(mode="after")
    def dc_scope_only(self) -> "FuseInterruptingRating":
        if (self.dc_time_constant is not None or self.dc_fault_current_basis is not None) and (
            self.circuit_kind != "DC" or self.rated_circuit_kind != "DC"
        ):
            raise ValueError("DC time-constant scope requires a DC circuit and DC rating")
        return self
