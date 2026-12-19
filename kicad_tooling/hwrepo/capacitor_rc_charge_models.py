"""Reviewed passive RC charging envelope."""

from pydantic import Field, model_validator

from .capacitor_charge_resistance_scope import validate_charge_resistance_scope
from .capacitor_rc_charge_path_models import CapacitorChargeResistor
from .capacitor_rc_charge_stress_models import CapacitorChargeStress
from .capacitor_rc_loaded_source_models import CapacitorLoadedSourcePeaks
from .capacitor_rc_loaded_stress_models import CapacitorLoadedChargeStress
from .capacitor_rc_source_limits import CapacitorChargeSourceLimits
from .capacitor_resistive_bypass_models import CapacitorResistiveBypass
from .model_primitives import ElectricalPositive, NonEmptyText, NonNegativeMeasure, StrictModel
from .power_path_models import PowerPathEndpointRequirement


class CapacitorRcCharge(StrictModel):
    """Bounds for an ideal voltage source charging through series resistance."""

    minimum_source_voltage_v: ElectricalPositive
    maximum_source_voltage_v: ElectricalPositive
    minimum_initial_voltage_v: NonNegativeMeasure
    minimum_series_resistance_ohm: ElectricalPositive
    maximum_series_resistance_ohm: ElectricalPositive
    maximum_capacitance_f: ElectricalPositive
    allowable_initial_current_a: ElectricalPositive
    target_voltage_v: ElectricalPositive
    allowable_charge_time_s: ElectricalPositive
    source_basis: NonEmptyText
    resistance_basis: NonEmptyText
    capacitance_basis: NonEmptyText
    target_basis: NonEmptyText
    current_basis: NonEmptyText
    time_basis: NonEmptyText
    resistor: CapacitorChargeResistor | None = None
    stress: CapacitorChargeStress | None = None
    bypass: CapacitorResistiveBypass | None = None
    source_endpoint: PowerPathEndpointRequirement | None = None
    source_limits: CapacitorChargeSourceLimits | None = None
    maximum_initial_voltage_v: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    initial_voltage_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    maximum_parallel_load_a: NonNegativeMeasure | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    parallel_load_basis: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)
    loaded_stress: CapacitorLoadedChargeStress | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    loaded_source_peaks: CapacitorLoadedSourcePeaks | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    allowable_reverse_current_a: ElectricalPositive | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    reverse_current_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "CapacitorRcCharge":
        if (self.maximum_parallel_load_a is None) != (self.parallel_load_basis is None):
            raise ValueError("Charge parallel load requires a value and basis")
        if self.maximum_parallel_load_a and (
            self.stress is not None or self.source_limits is not None
        ):
            raise ValueError("Loaded charging requires separate source and resistor stress models")
        if self.loaded_stress is not None and (
            self.maximum_parallel_load_a is None
            or self.resistor is None
            or self.maximum_initial_voltage_v is None
        ):
            raise ValueError(
                "Loaded peak stress requires load, mapped resistor and initial voltage bounds"
            )
        if self.loaded_stress is not None and self.stress is not None:
            raise ValueError("Loaded peak stress and unloaded pulse stress cannot be combined")
        if self.loaded_source_peaks is not None and (
            self.maximum_parallel_load_a is None
            or self.source_endpoint is None
            or self.source_limits is not None
        ):
            raise ValueError(
                "Loaded source peaks require a mapped source, declared load and no full-charge limits"
            )
        if (self.maximum_initial_voltage_v is None) != (self.initial_voltage_basis is None):
            raise ValueError("Maximum initial voltage requires its reviewed basis")
        if (self.allowable_reverse_current_a is None) != (self.reverse_current_basis is None):
            raise ValueError("Reverse charge current requires its reviewed basis")
        if self.allowable_reverse_current_a is not None and self.maximum_initial_voltage_v is None:
            raise ValueError("Reverse charge current requires maximum initial voltage")
        if (
            self.source_limits is not None
            and any(
                value is not None
                for value in (
                    self.source_limits.maximum_returned_charge_c,
                    self.source_limits.maximum_returned_energy_j,
                    self.source_limits.maximum_returned_peak_power_w,
                )
            )
            and self.maximum_initial_voltage_v is None
        ):
            raise ValueError("Returned source limits require maximum initial voltage")
        if self.maximum_initial_voltage_v is not None and (
            self.maximum_initial_voltage_v < self.minimum_initial_voltage_v
        ):
            raise ValueError("Initial charge voltage bounds must be ordered")
        if self.source_endpoint is not None:
            if self.source_endpoint.role != "endpoint":
                raise ValueError("Charge source must be a power endpoint")
            if self.resistor is None or self.source_endpoint.net not in self.resistor.nets:
                raise ValueError("Charge source endpoint must meet the mapped resistor")
            if self.source_endpoint.reference.casefold() == self.resistor.reference.casefold():
                raise ValueError("Charge source endpoint must differ from the resistor")
        if self.stress is not None and self.resistor is None:
            raise ValueError("Charge stress requires a mapped resistor")
        if self.bypass is not None and self.resistor is None:
            raise ValueError("Charge bypass screening requires a mapped resistor")
        if (
            self.resistor is not None
            and self.resistor.minimum_nominal_ohm is not None
            and self.resistor.maximum_nominal_ohm is not None
            and (
                self.resistor.minimum_nominal_ohm < self.minimum_series_resistance_ohm
                or self.resistor.maximum_nominal_ohm > self.maximum_series_resistance_ohm
            )
        ):
            raise ValueError("Nominal charge resistance bounds must fit the series bounds")
        if self.minimum_source_voltage_v > self.maximum_source_voltage_v:
            raise ValueError("Charge source bounds must be ordered")
        if self.minimum_series_resistance_ohm > self.maximum_series_resistance_ohm:
            raise ValueError("Charge resistance bounds must be ordered")
        validate_charge_resistance_scope(self)
        if self.minimum_initial_voltage_v >= self.maximum_source_voltage_v:
            raise ValueError("Initial voltage must be below the source voltage")
        if (
            not self.minimum_initial_voltage_v
            < self.target_voltage_v
            < self.minimum_source_voltage_v
        ):
            raise ValueError("Charge target must lie between initial and source voltage")
        return self
