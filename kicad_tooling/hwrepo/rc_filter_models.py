"""Typed project requirements for first-order RC filter checks."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    CapacitancePf,
    Digest,
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    Reference,
    ResistorReference,
    StrictModel,
)
from .rc_capacitor_voltage import RcCapacitorVoltageLimit
from .rc_fault_resistor_stress import RcFaultResistorLimits
from .rc_fault_source_current import RcFaultSourceCurrentLimits
from .rc_filter_fault_replay import retained_rc_faults_match
from .rc_filter_faults import RcFaultLimits, RcFaultResult
from .rc_passband import RcPassbandRequirement
from .rc_receiver_load import RcReceiverLoad
from .rc_resistor_power import RcResistorPowerLimit
from .rc_settling import RcSettlingBudget
from .rc_stopband import RcStopbandRequirement


class RcFilterTerminations(StrictModel):
    """Independent resistive source and load bounds for an ideal RC low-pass."""

    source_minimum_ohms: NonNegativeMeasure
    source_maximum_ohms: NonNegativeMeasure
    load_minimum_ohms: ElectricalPositive
    load_maximum_ohms: ElectricalPositive
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> RcFilterTerminations:
        if (
            self.source_minimum_ohms > self.source_maximum_ohms
            or self.load_minimum_ohms > self.load_maximum_ohms
        ):
            raise ValueError("RC filter termination ranges must be ordered")
        return self


class RcFilterCoverageEntry(StrictModel):
    """One explicitly mapped first-order RC filter checked against the native netlist."""

    id: Identifier
    resistor_reference: ResistorReference
    capacitor_reference: Identifier
    status: Literal["COMPLETE", "INCOMPLETE", "OUT_OF_RANGE"]
    input_net: NetName
    filtered_net: NetName
    reference_net: NetName
    formula: Literal["1/(2*pi*R*C)"] = "1/(2*pi*R*C)"
    resistance_ohms: ElectricalPositive | None = None
    capacitance_pf: CapacitancePf | None = None
    calculated_corner_hz: ElectricalPositive | None = None
    calculated_corner_minimum_hz: ElectricalPositive | None = None
    calculated_corner_maximum_hz: ElectricalPositive | None = None
    resistor_tolerance_percent: ElectricalPositive | None = None
    capacitor_tolerance_percent: ElectricalPositive | None = None
    tolerance_basis: NonEmptyText | None = None
    terminations: RcFilterTerminations | None = None
    receiver_load: RcReceiverLoad | None = None
    fault_source_current_limits: RcFaultSourceCurrentLimits | None = None
    fault_source_current_minimum_a: float | None = None
    fault_source_current_maximum_a: float | None = None
    fault_resistor_limits: RcFaultResistorLimits | None = None
    fault_resistor_voltage_maximum_v: NonNegativeMeasure | None = None
    fault_resistor_power_maximum_w: NonNegativeMeasure | None = None
    fault_limits: RcFaultLimits | None = None
    fault_results: tuple[RcFaultResult, ...] = ()
    fault_resistance_decimal_ohms: NonEmptyText | None = None
    loaded_corner_minimum_hz: ElectricalPositive | None = None
    loaded_corner_maximum_hz: ElectricalPositive | None = None
    passband: RcPassbandRequirement | None = None
    calculated_passband_gain_minimum: ElectricalPositive | None = None
    stopband: RcStopbandRequirement | None = None
    calculated_stopband_gain_maximum: ElectricalPositive | None = None
    settling_budget: RcSettlingBudget | None = None
    calculated_settling_maximum_ns: ElectricalPositive | None = None
    capacitor_voltage_limit: RcCapacitorVoltageLimit | None = None
    calculated_capacitor_dc_voltage_maximum_v: ElectricalPositive | None = None
    power_limit: RcResistorPowerLimit | None = None
    calculated_resistor_power_maximum_w: ElectricalPositive | None = None
    loaded_dc_gain_minimum: ElectricalPositive | None = None
    loaded_dc_gain_maximum: ElectricalPositive | None = None
    minimum_dc_gain: ElectricalPositive | None = None
    maximum_dc_gain: ElectricalPositive | None = None
    dc_gain_basis: NonEmptyText | None = None
    target_minimum_corner_hz: ElectricalPositive
    target_maximum_corner_hz: ElectricalPositive
    nominal_resistance_range_ohms: tuple[ElectricalPositive, ElectricalPositive]
    nominal_capacitance_range_pf: tuple[CapacitancePf, CapacitancePf]
    pin_nets: Mapping[Reference, tuple[NetName, ...]] = Field(default_factory=dict)
    expected_resistor_part_id: Identifier | None = None
    expected_capacitor_part_id: Identifier | None = None
    resistor_part_id: Identifier | None = None
    capacitor_part_id: Identifier | None = None
    expected_capacitor_signal_function: NonEmptyText | None = None
    expected_capacitor_reference_function: NonEmptyText | None = None
    capacitor_signal_function: NonEmptyText | None = None
    capacitor_reference_function: NonEmptyText | None = None
    unlisted_parallel_components: tuple[Identifier, ...] = ()
    basis: NonEmptyText
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def gain_requires_tolerances(self) -> RcFilterCoverageEntry:
        if (self.fault_source_current_minimum_a is None) != (
            self.fault_source_current_maximum_a is None
        ):
            raise ValueError("RC fault source current bounds must be supplied together")
        if (
            self.status == "COMPLETE"
            and self.fault_source_current_limits is not None
            and self.fault_source_current_minimum_a is None
        ):
            raise ValueError("Complete RC fault source current requires calculated bounds")
        if (self.fault_resistor_voltage_maximum_v is None) != (
            self.fault_resistor_power_maximum_w is None
        ):
            raise ValueError("RC fault resistor stress bounds must be supplied together")
        if (
            self.status == "COMPLETE"
            and self.fault_resistor_limits is not None
            and self.fault_resistor_voltage_maximum_v is None
        ):
            raise ValueError("Complete RC fault resistor stress requires calculated bounds")
        if (
            self.fault_results or self.fault_resistor_voltage_maximum_v is not None
        ) and not retained_rc_faults_match(self):
            raise ValueError("RC fault results must match retained source evidence")
        if self.status == "COMPLETE" and self.fault_limits is not None and not self.fault_results:
            raise ValueError("Complete RC fault coverage requires calculated bounds")
        if self.minimum_dc_gain is not None and (
            self.resistor_tolerance_percent is None
            or self.capacitor_tolerance_percent is None
            or self.tolerance_basis is None
        ):
            raise ValueError("RC DC gain evidence requires component tolerance bounds")
        return self


class RcFilterCoverageReport(StrictModel):
    """Coverage of authored RC filter requirements against source-bound netlists."""

    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = "NOT_REQUESTED"
    scope: NonEmptyText = (
        "Only explicitly mapped first-order series-resistor/shunt-capacitor low-pass networks "
        "are checked. Optional authored component tolerances bound the cutoff estimate. "
        "Source/load impedance, transient behavior, and higher-order filters are outside scope."
    )
    netlist_sha256: Digest | None = None
    entries: tuple[RcFilterCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_configured(self) -> RcFilterCoverageReport:
        if self.status == "NOT_REQUESTED" and self.entries:
            raise ValueError("Not-requested RC filter coverage cannot contain entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and self.netlist_sha256 is None:
            raise ValueError("Configured RC filter coverage must bind a native netlist hash")
        if self.status in {"COMPLETE", "INCOMPLETE"}:
            has_incomplete_entry = any(entry.status == "INCOMPLETE" for entry in self.entries)
            status_matches_entries = (
                bool(self.entries) and not has_incomplete_entry
                if self.status == "COMPLETE"
                else has_incomplete_entry
            )
            if not status_matches_entries:
                raise ValueError("RC filter coverage status must match its entries")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked RC filter coverage must explain the evidence gap")
        return self


class RcFilterRequirement(StrictModel):
    """Reviewed identity, topology, values, and corner range for one RC low-pass."""

    id: Identifier
    resistor_reference: ResistorReference
    expected_resistor_symbol: NonEmptyText
    expected_resistor_footprint: NonEmptyText
    expected_resistor_part_id: Identifier | None = None
    resistor_first_pin: Reference
    resistor_second_pin: Reference
    capacitor_reference: Identifier
    expected_capacitor_symbol: NonEmptyText
    expected_capacitor_footprint: NonEmptyText
    expected_capacitor_part_id: Identifier | None = None
    capacitor_signal_pin: Reference
    capacitor_reference_pin: Reference
    expected_capacitor_signal_function: NonEmptyText | None = None
    expected_capacitor_reference_function: NonEmptyText | None = None
    input_net: NetName
    filtered_net: NetName
    reference_net: NetName
    minimum_nominal_resistance_ohms: ElectricalPositive
    maximum_nominal_resistance_ohms: ElectricalPositive
    minimum_nominal_capacitance_pf: CapacitancePf
    maximum_nominal_capacitance_pf: CapacitancePf
    minimum_target_corner_hz: ElectricalPositive
    maximum_target_corner_hz: ElectricalPositive
    resistor_tolerance_percent: (
        Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)] | None
    ) = None
    capacitor_tolerance_percent: (
        Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)] | None
    ) = None
    tolerance_basis: NonEmptyText | None = None
    terminations: RcFilterTerminations | None = None
    receiver_load: RcReceiverLoad | None = None
    fault_source_current_limits: RcFaultSourceCurrentLimits | None = None
    fault_resistor_limits: RcFaultResistorLimits | None = None
    fault_limits: RcFaultLimits | None = None
    passband: RcPassbandRequirement | None = None
    stopband: RcStopbandRequirement | None = None
    settling_budget: RcSettlingBudget | None = None
    capacitor_voltage_limit: RcCapacitorVoltageLimit | None = None
    power_limit: RcResistorPowerLimit | None = None
    minimum_dc_gain: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)] | None = None
    maximum_dc_gain: Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)] | None = None
    dc_gain_basis: NonEmptyText | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def complete_first_order_map(self) -> RcFilterRequirement:
        if self.fault_source_current_limits is not None and self.fault_limits is None:
            raise ValueError("RC fault source current requires fault voltage limits")
        if self.fault_resistor_limits is not None and self.fault_limits is None:
            raise ValueError("RC fault resistor stress requires fault voltage limits")
        if self.fault_limits is not None and (
            self.terminations is None or self.resistor_tolerance_percent is None
        ):
            raise ValueError("RC fault screen requires terminations and resistor tolerance")
        if self.receiver_load is not None and (
            self.terminations is None
            or self.receiver_load.reference.casefold()
            in {self.resistor_reference.casefold(), self.capacitor_reference.casefold()}
        ):
            raise ValueError("RC receiver load requires terminations and a distinct component")
        if self.terminations is not None and (
            self.resistor_tolerance_percent is None or self.capacitor_tolerance_percent is None
        ):
            raise ValueError("Loaded RC corner requires component tolerance bounds")
        if self.passband is not None and (
            self.terminations is None
            or self.resistor_tolerance_percent is None
            or self.capacitor_tolerance_percent is None
        ):
            raise ValueError("RC passband requires terminations and component tolerances")
        if self.stopband is not None and (
            self.terminations is None
            or self.resistor_tolerance_percent is None
            or self.capacitor_tolerance_percent is None
        ):
            raise ValueError("RC stopband requires terminations and component tolerances")
        if self.settling_budget is not None and (
            self.terminations is None
            or self.resistor_tolerance_percent is None
            or self.capacitor_tolerance_percent is None
        ):
            raise ValueError("RC settling budget requires terminations and component tolerances")
        if self.capacitor_voltage_limit is not None and (
            self.terminations is None or self.resistor_tolerance_percent is None
        ):
            raise ValueError(
                "RC capacitor voltage limit requires terminations and resistor tolerance"
            )
        if self.power_limit is not None and (
            self.terminations is None or self.resistor_tolerance_percent is None
        ):
            raise ValueError("RC power limit requires terminations and resistor tolerance")
        if (self.expected_capacitor_signal_function is None) != (
            self.expected_capacitor_reference_function is None
        ):
            raise ValueError("RC capacitor functions must be supplied together")
        gain_fields = (
            self.minimum_dc_gain is not None,
            self.maximum_dc_gain is not None,
            self.dc_gain_basis is not None,
        )
        if any(gain_fields) and (not all(gain_fields) or self.terminations is None):
            raise ValueError("RC DC gain requires ordered bounds, basis and terminations")
        if self.minimum_dc_gain is not None and (
            self.resistor_tolerance_percent is None or self.capacitor_tolerance_percent is None
        ):
            raise ValueError("RC DC gain requires component tolerance bounds")
        if (
            self.minimum_dc_gain is not None
            and self.maximum_dc_gain is not None
            and self.minimum_dc_gain > self.maximum_dc_gain
        ):
            raise ValueError("RC DC gain bounds are reversed")
        supplied = (
            self.resistor_tolerance_percent is not None,
            self.capacitor_tolerance_percent is not None,
            self.tolerance_basis is not None,
        )
        if any(supplied) and not all(supplied):
            raise ValueError("RC filter tolerances and basis must be supplied together")
        resistor_prefix = f"{self.resistor_reference}.".casefold()
        capacitor_prefix = f"{self.capacitor_reference}.".casefold()
        if any(
            not pin.casefold().startswith(resistor_prefix)
            for pin in (self.resistor_first_pin, self.resistor_second_pin)
        ):
            raise ValueError("RC filter resistor pins must belong to the declared resistor")
        if any(
            not pin.casefold().startswith(capacitor_prefix)
            for pin in (self.capacitor_signal_pin, self.capacitor_reference_pin)
        ):
            raise ValueError("RC filter capacitor pins must belong to the declared capacitor")
        pins = (
            self.resistor_first_pin,
            self.resistor_second_pin,
            self.capacitor_signal_pin,
            self.capacitor_reference_pin,
        )
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("RC filter pin mappings must be unique")
        if (
            len(
                {
                    self.input_net.casefold(),
                    self.filtered_net.casefold(),
                    self.reference_net.casefold(),
                }
            )
            != 3
        ):
            raise ValueError("RC filter input, filtered, and reference nets must be distinct")
        if self.resistor_reference.casefold() == self.capacitor_reference.casefold():
            raise ValueError("RC filter resistor and capacitor references must differ")
        if self.minimum_nominal_resistance_ohms > self.maximum_nominal_resistance_ohms:
            raise ValueError("RC filter resistance range is reversed")
        if self.minimum_nominal_capacitance_pf > self.maximum_nominal_capacitance_pf:
            raise ValueError("RC filter capacitance range is reversed")
        if self.minimum_target_corner_hz > self.maximum_target_corner_hz:
            raise ValueError("RC filter target corner range is reversed")
        return self


class RcFilterMap(StrictModel):
    """Project-authored scope for deterministic first-order RC filter checks."""

    filters: Annotated[tuple[RcFilterRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_filter_parts(self) -> RcFilterMap:
        if len({item.id.casefold() for item in self.filters}) != len(self.filters):
            raise ValueError("RC filter IDs must be unique")
        references = [
            reference.casefold()
            for item in self.filters
            for reference in (item.resistor_reference, item.capacitor_reference)
        ]
        if len(set(references)) != len(references):
            raise ValueError("A component can belong to only one mapped RC filter")
        return self
