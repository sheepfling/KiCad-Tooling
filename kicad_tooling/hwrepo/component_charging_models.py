"""Reviewed linear-ramp capacitor charging envelope."""

from typing import Annotated

from pydantic import Field, model_validator

from .capacitor_hold_up_endpoint_models import validate_hold_up_return
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel
from .power_path_models import PowerPathEndpointRequirement


class CapacitorChargingEnvelope(StrictModel):
    """Source-current budget for a declared linear capacitor voltage ramp."""

    maximum_capacitance_f: ElectricalPositive
    voltage_change_v: ElectricalPositive
    minimum_ramp_s: ElectricalPositive
    concurrent_load_a: NonNegativeMeasure
    allowable_source_current_a: ElectricalPositive
    capacitance_basis: NonEmptyText
    ramp_basis: NonEmptyText
    source_current_basis: NonEmptyText


class CapacitorHoldUpEnvelope(StrictModel):
    """Reviewed constant-current discharge between two voltage thresholds."""

    minimum_effective_capacitance_f: ElectricalPositive
    minimum_initial_voltage_v: ElectricalPositive
    minimum_final_voltage_v: NonNegativeMeasure
    maximum_load_current_a: ElectricalPositive
    required_duration_s: ElectricalPositive
    capacitance_basis: NonEmptyText
    load_basis: NonEmptyText
    voltage_basis: NonEmptyText
    maximum_series_resistance_ohm: NonNegativeMeasure | None = None
    series_resistance_basis: NonEmptyText | None = None
    maximum_parallel_current_a: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    parallel_current_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    maximum_leakage_conductance_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    leakage_conductance_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    load_endpoint: PowerPathEndpointRequirement | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    return_endpoint: PowerPathEndpointRequirement | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def descending_voltage(self) -> "CapacitorHoldUpEnvelope":
        if self.load_endpoint is not None and self.load_endpoint.role != "endpoint":
            raise ValueError("Hold-up load must be an endpoint")
        validate_hold_up_return(self.load_endpoint, self.return_endpoint)
        if (self.maximum_parallel_current_a is None) != (self.parallel_current_basis is None):
            raise ValueError("Hold-up parallel current requires a value and basis")
        if (self.maximum_series_resistance_ohm is None) != (self.series_resistance_basis is None):
            raise ValueError("Hold-up series resistance requires a value and basis")
        if (self.maximum_leakage_conductance_s is None) != (self.leakage_conductance_basis is None):
            raise ValueError("Hold-up leakage conductance requires its reviewed basis")
        if (
            self.maximum_leakage_conductance_s is not None
            and (self.maximum_series_resistance_ohm or 0) != 0
        ):
            raise ValueError("Conductance hold-up requires zero series resistance")
        if self.minimum_initial_voltage_v <= self.minimum_final_voltage_v:
            raise ValueError("Hold-up initial voltage must exceed the final voltage")
        return self


class CapacitorConstantPowerHoldUp(StrictModel):
    """Reviewed constant-power discharge with a conservative efficiency bound."""

    minimum_effective_capacitance_f: ElectricalPositive
    minimum_initial_voltage_v: ElectricalPositive
    minimum_final_voltage_v: ElectricalPositive
    maximum_load_power_w: ElectricalPositive
    minimum_efficiency: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    required_duration_s: ElectricalPositive
    capacitance_basis: NonEmptyText
    load_basis: NonEmptyText
    voltage_basis: NonEmptyText
    efficiency_basis: NonEmptyText
    maximum_series_resistance_ohm: NonNegativeMeasure | None = None
    series_resistance_basis: NonEmptyText | None = None
    maximum_parallel_power_w: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    parallel_power_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)
    maximum_leakage_conductance_s: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    leakage_conductance_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    load_endpoint: PowerPathEndpointRequirement | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    return_endpoint: PowerPathEndpointRequirement | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def descending_voltage(self) -> "CapacitorConstantPowerHoldUp":
        if self.load_endpoint is not None and self.load_endpoint.role != "endpoint":
            raise ValueError("Hold-up load must be an endpoint")
        validate_hold_up_return(self.load_endpoint, self.return_endpoint)
        if (self.maximum_parallel_power_w is None) != (self.parallel_power_basis is None):
            raise ValueError("Constant-power parallel load requires a value and basis")
        if (self.maximum_series_resistance_ohm is None) != (self.series_resistance_basis is None):
            raise ValueError("Constant-power series resistance requires a value and basis")
        if (self.maximum_leakage_conductance_s is None) != (self.leakage_conductance_basis is None):
            raise ValueError("Constant-power leakage conductance requires its reviewed basis")
        if (
            self.maximum_leakage_conductance_s is not None
            and self.maximum_series_resistance_ohm is not None
        ):
            raise ValueError("Constant-power conductance hold-up excludes series resistance")
        if self.minimum_initial_voltage_v <= self.minimum_final_voltage_v:
            raise ValueError("Hold-up initial voltage must exceed the final voltage")
        return self
