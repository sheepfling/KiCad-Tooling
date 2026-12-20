"""Typed project-authored component voltage and power rating contracts."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .capacitor_discharge_time_models import CapacitorDischargeTime
from .capacitor_effective_scope_models import CapacitorEffectiveScope
from .capacitor_rc_charge_models import CapacitorRcCharge
from .capacitor_ripple_spectrum_models import CapacitorRippleSpectrum
from .capacitor_series_models import SeriesCapacitorSharing
from .capacitor_stored_charge_models import CapacitorStoredChargeLimit
from .capacitor_stored_energy_models import CapacitorStoredEnergyLimit
from .capacitor_symbols import is_capacitor_symbol
from .component_charging_models import (
    CapacitorChargingEnvelope,
    CapacitorConstantPowerHoldUp,
    CapacitorHoldUpEnvelope,
)
from .component_power_derating_models import ComponentPowerDerating
from .component_pulse_models import ComponentPulseBudget
from .component_resistive_stress_models import ComponentResistiveStress
from .component_resistor_voltage_models import ComponentResistorVoltage
from .component_thermal_models import ComponentThermalBudget
from .component_transient_thermal_models import ComponentTransientThermal
from .component_voltage_transient_models import ComponentVoltageTransient
from .control_input_models import ControlElectricalType
from .fuse_interrupting_models import FuseInterruptingRating
from .model_primitives import (
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    Reference,
    StrictModel,
)


class ComponentVoltageRatingRequirement(StrictModel):
    """Reviewed voltage rating and operating-stress envelope for one exact part."""

    id: Identifier
    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    nets: Annotated[tuple[NetName, NetName], Field(min_length=2, max_length=2)]
    expected_pin_functions: (
        Annotated[tuple[NonEmptyText, NonEmptyText], Field(min_length=2, max_length=2)] | None
    ) = None
    expected_pin_electrical_types: (
        Annotated[
            tuple[ControlElectricalType, ControlElectricalType], Field(min_length=2, max_length=2)
        ]
        | None
    ) = None
    effective_capacitance_scope: CapacitorEffectiveScope | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    voltage_transient: ComponentVoltageTransient | None = None
    rc_charge: CapacitorRcCharge | None = None
    discharge_time: CapacitorDischargeTime | None = None
    stored_energy_limit: CapacitorStoredEnergyLimit | None = None
    stored_charge_limit: CapacitorStoredChargeLimit | None = None
    charging_envelope: CapacitorChargingEnvelope | None = None
    hold_up_envelope: CapacitorHoldUpEnvelope | None = None
    constant_power_hold_up: CapacitorConstantPowerHoldUp | None = None
    rated_working_voltage_v: ElectricalPositive
    maximum_expected_voltage_v: NonNegativeMeasure
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    rating_source: NonEmptyText
    rating_conditions: NonEmptyText
    stress_basis: NonEmptyText
    derated_allowable_voltage_v: ElectricalPositive | None = None
    voltage_derating_basis: NonEmptyText | None = None
    ripple_allowable_current_a_rms: ElectricalPositive | None = None
    maximum_expected_ripple_current_a_rms: NonNegativeMeasure | None = None
    ripple_current_basis: NonEmptyText | None = None
    ripple_rating_source: NonEmptyText | None = None
    ripple_rating_conditions: NonEmptyText | None = None
    ripple_esr_max_ohm: ElectricalPositive | None = None
    ripple_loss_allowable_w: ElectricalPositive | None = None
    ripple_loss_basis: NonEmptyText | None = None
    ripple_spectrum: CapacitorRippleSpectrum | None = None
    maximum_expected_reverse_voltage_v: NonNegativeMeasure | None = None
    allowable_reverse_voltage_v: NonNegativeMeasure | None = None
    reverse_voltage_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def exact_component_pin_pair(self) -> ComponentVoltageRatingRequirement:
        if (
            self.effective_capacitance_scope is not None
            or self.rc_charge is not None
            or self.discharge_time is not None
            or self.stored_energy_limit is not None
            or self.stored_charge_limit is not None
            or self.charging_envelope is not None
            or self.hold_up_envelope is not None
            or self.constant_power_hold_up is not None
            or self.ripple_spectrum is not None
        ) and not is_capacitor_symbol(self.expected_symbol):
            raise ValueError("Capacitor checks require a recognized capacitor symbol")
        if self.effective_capacitance_scope is not None and not any(
            value is not None
            for value in (
                self.rc_charge,
                self.discharge_time,
                self.stored_energy_limit,
                self.stored_charge_limit,
                self.charging_envelope,
                self.hold_up_envelope,
                self.constant_power_hold_up,
            )
        ):
            raise ValueError("Effective capacitance scope requires a capacitor calculation")
        if (
            self.stored_energy_limit is not None
            and self.stored_energy_limit.maximum_internal_voltage_v
            < self.maximum_expected_voltage_v
        ):
            raise ValueError("Stored-energy voltage bound cannot be below expected voltage")
        if (
            self.stored_charge_limit is not None
            and self.stored_charge_limit.maximum_internal_voltage_v
            < self.maximum_expected_voltage_v
        ):
            raise ValueError("Stored-charge voltage bound cannot be below expected voltage")
        if self.ripple_spectrum is not None and self.ripple_esr_max_ohm is not None:
            raise ValueError("Choose a single ESR loss model or a ripple spectrum")
        if (
            self.ripple_spectrum is not None
            and self.maximum_expected_ripple_current_a_rms is not None
        ):
            raise ValueError("Choose a single ripple-current model or a ripple spectrum")
        ripple_fields = (
            self.ripple_allowable_current_a_rms,
            self.maximum_expected_ripple_current_a_rms,
            self.ripple_current_basis,
            self.ripple_rating_source,
            self.ripple_rating_conditions,
        )
        if any(value is not None for value in ripple_fields) and any(
            value is None for value in ripple_fields
        ):
            raise ValueError(
                "Ripple current review requires allowance, RMS stress, source, conditions, and basis"
            )
        loss_fields = (
            self.ripple_esr_max_ohm,
            self.ripple_loss_allowable_w,
            self.ripple_loss_basis,
        )
        if any(value is not None for value in loss_fields) and (
            any(value is None for value in loss_fields)
            or self.maximum_expected_ripple_current_a_rms is None
        ):
            raise ValueError(
                "Ripple loss review requires RMS current, maximum ESR, power allowance, and basis"
            )
        if (self.derated_allowable_voltage_v is None) != (self.voltage_derating_basis is None):
            raise ValueError("Voltage derating requires an allowable voltage and basis")
        if (
            self.derated_allowable_voltage_v is not None
            and self.derated_allowable_voltage_v > self.rated_working_voltage_v
        ):
            raise ValueError("Derated voltage cannot exceed the source-rated working voltage")
        reverse_fields = (
            self.maximum_expected_reverse_voltage_v,
            self.allowable_reverse_voltage_v,
            self.reverse_voltage_basis,
        )
        if any(value is not None for value in reverse_fields) and any(
            value is None for value in reverse_fields
        ):
            raise ValueError("Reverse-voltage review requires stress, allowance, and basis")
        if self.nets[0] == self.nets[1] and (
            self.maximum_expected_voltage_v > 0
            or (self.maximum_expected_reverse_voltage_v or 0) > 0
        ):
            raise ValueError("Nonzero voltage stress requires distinct declared nets")
        if any(
            "." not in pin or pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            for pin in self.pins
        ):
            raise ValueError("Component voltage-rating pins must belong to the declared reference")
        if len({pin.casefold() for pin in self.pins}) != 2:
            raise ValueError("Component voltage-rating pins must be unique")
        return self


class ComponentVoltageRatingAnalysis(StrictModel):
    """Project-owned exact-part voltage-rating and stress comparisons."""

    mode: Literal["required"] = "required"
    basis: NonEmptyText
    requirements: Annotated[tuple[ComponentVoltageRatingRequirement, ...], Field(min_length=1)]
    series_sharing: tuple[SeriesCapacitorSharing, ...] = ()

    @model_validator(mode="after")
    def unique_parts(self) -> ComponentVoltageRatingAnalysis:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Component voltage-rating requirement IDs must be unique")
        if len({item.reference.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Each component may have one voltage-rating requirement")
        from .capacitor_series_topology import validate_series_sharing

        validate_series_sharing(self.requirements, self.series_sharing)
        return self


class ComponentPowerRatingRequirement(StrictModel):
    """Reviewed power rating and dissipation envelope for one exact two-pin part."""

    id: Identifier
    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier
    pins: Annotated[tuple[Reference, Reference], Field(min_length=2, max_length=2)]
    nets: Annotated[tuple[NetName, NetName], Field(min_length=2, max_length=2)]
    expected_pin_functions: (
        Annotated[tuple[NonEmptyText, NonEmptyText], Field(min_length=2, max_length=2)] | None
    ) = None
    expected_pin_electrical_types: (
        Annotated[
            tuple[ControlElectricalType, ControlElectricalType], Field(min_length=2, max_length=2)
        ]
        | None
    ) = None
    rated_power_w: ElectricalPositive
    derated_allowable_power_w: ElectricalPositive
    maximum_expected_power_w: NonNegativeMeasure
    maximum_utilization_fraction: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
    rating_source: NonEmptyText
    rating_conditions: NonEmptyText
    derating_basis: NonEmptyText
    stress_basis: NonEmptyText
    fuse_interrupting: FuseInterruptingRating | None = None
    thermal_budget: ComponentThermalBudget | None = None
    transient_thermal: ComponentTransientThermal | None = None
    power_derating: ComponentPowerDerating | None = None
    resistive_stress: ComponentResistiveStress | None = None
    resistor_voltage: ComponentResistorVoltage | None = None
    pulse_budget: ComponentPulseBudget | None = None

    @model_validator(mode="after")
    def exact_component_pin_pair(self) -> ComponentPowerRatingRequirement:
        if (
            self.power_derating is not None
            and self.power_derating.thermal_reference is not None
            and self.thermal_budget is None
            and self.power_derating.thermal_reference != "component-peak"
        ):
            raise ValueError("A derating thermal reference requires a steady-state thermal budget")
        if (
            self.power_derating is not None
            and self.power_derating.thermal_reference == "component-peak"
            and self.transient_thermal is None
        ):
            raise ValueError(
                "A component-peak derating reference requires transient thermal evidence"
            )
        if (
            self.transient_thermal is not None
            and self.transient_thermal.initial_thermal_reference is not None
            and self.thermal_budget is None
        ):
            raise ValueError("A transient steady-state reference requires a thermal budget")
        if (
            self.transient_thermal is not None
            and self.pulse_budget is not None
            and (
                self.transient_thermal.maximum_pulse_power_w
                < self.pulse_budget.maximum_pulse_power_w
                or self.transient_thermal.maximum_pulse_duration_s
                < self.pulse_budget.maximum_pulse_duration_s
            )
        ):
            raise ValueError("Transient thermal bounds must cover the declared pulse budget")
        if self.resistor_voltage is not None and (
            self.expected_symbol != "Device:R" or self.nets[0] == self.nets[1]
        ):
            raise ValueError("Resistor voltage requires a resistor across distinct nets")
        if self.power_derating is not None and any(
            point.allowable_power_w > self.rated_power_w for point in self.power_derating.points
        ):
            raise ValueError("Derating curve cannot exceed the source-rated power")
        if any(
            "." not in pin or pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            for pin in self.pins
        ):
            raise ValueError("Component power-rating pins must belong to the declared reference")
        if len({pin.casefold() for pin in self.pins}) != 2:
            raise ValueError("Component power-rating pins must be unique")
        if self.fuse_interrupting is not None:
            if self.expected_symbol != "Device:Fuse":
                raise ValueError("Fuse interrupting rating requires the Device:Fuse symbol")
            if self.nets[0] == self.nets[1]:
                raise ValueError("A rated fuse must span distinct native nets")
        if self.derated_allowable_power_w > self.rated_power_w:
            raise ValueError("Derated allowable power cannot exceed the source-rated power")
        return self


class ComponentPowerRatingAnalysis(StrictModel):
    """Project-owned exact-part power-rating and dissipation comparisons."""

    mode: Literal["required"] = "required"
    basis: NonEmptyText
    requirements: Annotated[tuple[ComponentPowerRatingRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_parts(self) -> ComponentPowerRatingAnalysis:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Component power-rating requirement IDs must be unique")
        if len({item.reference.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Each component may have one power-rating requirement")
        return self
