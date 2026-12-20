"""Typed project requirements for regulator feedback checks."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    ElectricalPositive,
    FiniteMeasure,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeMeasure,
    Reference,
    ResistorReference,
    StrictModel,
)
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .regulator_divider_current import RegulatorDividerCurrentLimits
from .regulator_divider_power import RegulatorDividerPowerLimits
from .regulator_divider_voltage import RegulatorDividerVoltageLimits
from .regulator_feedback_replay import retained_regulator_matches
from .regulator_feedback_topology import RegulatorFeedbackPins
from .regulator_headroom import RegulatorHeadroomRequirement
from .regulator_minimum_load import RegulatorMinimumLoadRequirement
from .regulator_reverse_bias import RegulatorReverseBiasRequirement
from .regulator_thermal import RegulatorThermalRequirement


class FeedbackInputCurrentBounds(StrictModel):
    """Signed current into the FB pin, bounded by a reviewed source."""

    minimum_a: FiniteMeasure
    maximum_a: FiniteMeasure
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> FeedbackInputCurrentBounds:
        if self.minimum_a > self.maximum_a:
            raise ValueError("Feedback input current range is reversed")
        return self


class RegulatorFeedbackCoverageEntry(StrictModel):
    """One authored adjustable-regulator divider compared with native netlist evidence."""

    id: Identifier
    regulator_reference: Identifier
    status: Literal["COMPLETE", "INCOMPLETE", "OUT_OF_RANGE"]
    output_net: NetName
    reference_net: NetName
    feedback_net: NetName | None = None
    formula: Literal["Vref*(1+Rupper/Rlower)", "Vref*(1+Rupper/Rlower)+I_FB*Rupper"] = (
        "Vref*(1+Rupper/Rlower)"
    )
    reverse_bias: RegulatorReverseBiasRequirement | None = None
    calculated_reverse_voltage_v: NonNegativeMeasure | None = None
    headroom: RegulatorHeadroomRequirement | None = None
    calculated_headroom_margin_v: FiniteMeasure | None = None
    minimum_load: RegulatorMinimumLoadRequirement | None = None
    calculated_output_load_a: tuple[FiniteMeasure, FiniteMeasure] | None = None
    thermal: RegulatorThermalRequirement | None = None
    calculated_thermal_bounds: tuple[NonNegativeMeasure, FiniteMeasure] | None = None
    feedback_input_current: FeedbackInputCurrentBounds | None = None
    power_limits: RegulatorDividerPowerLimits | None = None
    current_limits: RegulatorDividerCurrentLimits | None = None
    calculated_branch_current_a: (
        tuple[FiniteMeasure, FiniteMeasure, FiniteMeasure, FiniteMeasure] | None
    ) = None
    voltage_limits: RegulatorDividerVoltageLimits | None = None
    calculated_upper_voltage_maximum_v: NonNegativeMeasure | None = None
    calculated_lower_voltage_maximum_v: NonNegativeMeasure | None = None
    calculated_upper_power_maximum_w: ElectricalPositive | None = None
    calculated_lower_power_maximum_w: ElectricalPositive | None = None
    feedback_reference_minimum_v: ElectricalPositive
    feedback_reference_maximum_v: ElectricalPositive
    target_output_minimum_v: ElectricalPositive
    target_output_maximum_v: ElectricalPositive
    nominal_resistance_ohms: Mapping[Identifier, ElectricalPositive] = Field(default_factory=dict)
    nominal_resistance_decimal_ohms: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    resistor_order: tuple[Identifier, Identifier] | None = None
    mapped_pins: RegulatorFeedbackPins | None = None
    resistor_tolerance_percent: Mapping[Identifier, ElectricalPositive] = Field(
        default_factory=dict
    )
    resistor_tolerance_basis: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    calculated_output_minimum_v: ElectricalPositive | None = None
    calculated_output_maximum_v: ElectricalPositive | None = None
    pin_nets: Mapping[Reference, tuple[NetName, ...]] = Field(default_factory=dict)
    basis: NonEmptyText
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def replay_calculations(self) -> RegulatorFeedbackCoverageEntry:
        if self.reverse_bias is None and self.calculated_reverse_voltage_v is not None:
            raise ValueError("Reverse voltage result requires an authored requirement")
        if self.minimum_load is None and self.calculated_output_load_a is not None:
            raise ValueError("Regulator output load results require an authored requirement")
        if self.thermal is not None and self.headroom is None:
            raise ValueError("Regulator thermal screening requires reviewed input bounds")
        if self.thermal is None and self.calculated_thermal_bounds is not None:
            raise ValueError("Regulator thermal results require an authored requirement")
        if self.headroom is None and self.calculated_headroom_margin_v is not None:
            raise ValueError("Regulator headroom result requires an authored requirement")
        if (self.calculated_output_minimum_v is None) != (self.calculated_output_maximum_v is None):
            raise ValueError("Regulator output bounds must be supplied together")
        if (self.calculated_upper_power_maximum_w is None) != (
            self.calculated_lower_power_maximum_w is None
        ):
            raise ValueError("Regulator power bounds must be supplied together")
        if (self.calculated_upper_voltage_maximum_v is None) != (
            self.calculated_lower_voltage_maximum_v is None
        ):
            raise ValueError("Regulator voltage stress bounds must be supplied together")
        if self.current_limits is None and self.calculated_branch_current_a is not None:
            raise ValueError("Regulator branch currents require authored limits")
        if self.voltage_limits is None and self.calculated_upper_voltage_maximum_v is not None:
            raise ValueError("Regulator voltage stress bounds require authored limits")
        if self.calculated_output_minimum_v is not None:
            if not retained_regulator_matches(self):
                raise ValueError("Regulator calculations must match retained source evidence")
        elif self.status == "COMPLETE":
            raise ValueError("Complete regulator coverage requires calculated output bounds")
        elif (
            self.calculated_reverse_voltage_v is not None
            or self.calculated_output_load_a is not None
            or self.calculated_headroom_margin_v is not None
            or self.calculated_thermal_bounds is not None
            or self.calculated_upper_power_maximum_w is not None
            or self.calculated_upper_voltage_maximum_v is not None
            or self.calculated_branch_current_a is not None
        ):
            raise ValueError("Regulator power bounds require output calculation evidence")
        return self


class RegulatorFeedbackCoverageReport(StrictModel):
    """Coverage of authored regulator-feedback requirements against native evidence."""

    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = "NOT_REQUESTED"
    scope: NonEmptyText = (
        "Only explicitly mapped conventional two-resistor adjustable feedback dividers are "
        "checked. The DC estimate uses authored bounds where supplied and does not establish "
        "stability, compensation, startup, load response, IC ratings, or PCB feedback routing."
    )
    netlist_sha256: Digest | None = None
    entries: tuple[RegulatorFeedbackCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_configured(self) -> RegulatorFeedbackCoverageReport:
        if self.status == "NOT_REQUESTED" and self.entries:
            raise ValueError("Not-requested regulator feedback coverage cannot contain entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and self.netlist_sha256 is None:
            raise ValueError(
                "Configured regulator feedback coverage must bind a native netlist hash"
            )
        if self.status in {"COMPLETE", "INCOMPLETE"}:
            has_incomplete_entry = any(entry.status == "INCOMPLETE" for entry in self.entries)
            status_matches_entries = (
                bool(self.entries) and not has_incomplete_entry
                if self.status == "COMPLETE"
                else has_incomplete_entry
            )
            if not status_matches_entries:
                raise ValueError("Regulator feedback coverage status must match its entries")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked regulator feedback coverage must explain the evidence gap")
        return self


class RegulatorDividerResistorRequirement(StrictModel):
    """One explicitly mapped side of a conventional regulator feedback divider."""

    reference: ResistorReference
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    feedback_pin: Reference
    rail_pin: Reference
    minimum_nominal_resistance_ohms: ElectricalPositive
    maximum_nominal_resistance_ohms: ElectricalPositive
    tolerance_percent: Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)] | None = None
    tolerance_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def local_distinct_pins_and_ordered_range(self) -> RegulatorDividerResistorRequirement:
        if any(
            not is_native_pin_reference(pin) or native_pin_key(pin)[0] != self.reference.casefold()
            for pin in (self.feedback_pin, self.rail_pin)
        ):
            raise ValueError("Regulator divider pins must belong to their declared resistor")
        if native_pin_key(self.feedback_pin) == native_pin_key(self.rail_pin):
            raise ValueError("Regulator divider feedback and rail pins must differ")
        if self.minimum_nominal_resistance_ohms > self.maximum_nominal_resistance_ohms:
            raise ValueError("Regulator divider nominal resistance range is reversed")
        if (self.tolerance_percent is None) != (self.tolerance_basis is None):
            raise ValueError("Regulator resistor tolerance and basis must be supplied together")
        return self


class RegulatorFeedbackRequirement(StrictModel):
    """Reviewed identity, pin map, reference range, and output range for one regulator."""

    id: Identifier
    regulator_reference: Identifier
    expected_regulator_value: NonEmptyText
    expected_regulator_symbol: NonEmptyText
    expected_regulator_footprint: NonEmptyText
    output_pin: Reference
    expected_output_pin_function: NonEmptyText
    feedback_pin: Reference
    expected_feedback_pin_function: NonEmptyText
    output_net: NetName
    reference_net: NetName
    upper_resistor: RegulatorDividerResistorRequirement
    lower_resistor: RegulatorDividerResistorRequirement
    minimum_feedback_reference_voltage_v: ElectricalPositive
    maximum_feedback_reference_voltage_v: ElectricalPositive
    minimum_target_output_voltage_v: ElectricalPositive
    maximum_target_output_voltage_v: ElectricalPositive
    reverse_bias: RegulatorReverseBiasRequirement | None = None
    headroom: RegulatorHeadroomRequirement | None = None
    minimum_load: RegulatorMinimumLoadRequirement | None = None
    thermal: RegulatorThermalRequirement | None = None
    feedback_input_current: FeedbackInputCurrentBounds | None = None
    power_limits: RegulatorDividerPowerLimits | None = None
    current_limits: RegulatorDividerCurrentLimits | None = None
    voltage_limits: RegulatorDividerVoltageLimits | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def conventional_divider_is_complete(self) -> RegulatorFeedbackRequirement:
        if (
            self.power_limits is not None
            or self.voltage_limits is not None
            or self.current_limits is not None
            or self.minimum_load is not None
        ) and self.upper_resistor.tolerance_percent is None:
            raise ValueError("Regulator limits require reviewed resistor tolerances")
        if self.reverse_bias is not None and self.headroom is None:
            raise ValueError("Regulator reverse-bias screening requires mapped input bounds")
        if self.thermal is not None and self.headroom is None:
            raise ValueError("Regulator thermal screening requires reviewed input bounds")
        if self.headroom is not None:
            if not is_native_pin_reference(self.headroom.input_pin) or (
                native_pin_key(self.headroom.input_pin)[0] != self.regulator_reference.casefold()
            ):
                raise ValueError("Regulator input pin must belong to the regulator")
            if native_pin_key(self.headroom.input_pin) in {
                native_pin_key(self.output_pin),
                native_pin_key(self.feedback_pin),
            }:
                raise ValueError("Regulator input, output and feedback pins must differ")
            if self.headroom.input_net.casefold() in {
                self.output_net.casefold(),
                self.reference_net.casefold(),
            }:
                raise ValueError("Regulator input must be distinct from output and reference")
        if any(
            not is_native_pin_reference(pin)
            or native_pin_key(pin)[0] != self.regulator_reference.casefold()
            for pin in (self.output_pin, self.feedback_pin)
        ):
            raise ValueError("Regulator output and feedback pins must belong to the regulator")
        if native_pin_key(self.output_pin) == native_pin_key(self.feedback_pin):
            raise ValueError("Regulator output and feedback pins must differ")
        references = (
            self.regulator_reference,
            self.upper_resistor.reference,
            self.lower_resistor.reference,
        )
        if len({reference.casefold() for reference in references}) != len(references):
            raise ValueError("Regulator and divider component references must be unique")
        pins = (
            self.output_pin,
            self.feedback_pin,
            self.upper_resistor.feedback_pin,
            self.upper_resistor.rail_pin,
            self.lower_resistor.feedback_pin,
            self.lower_resistor.rail_pin,
        )
        if len({native_pin_key(pin) for pin in pins}) != len(pins):
            raise ValueError("Regulator feedback pin mappings must be unique")
        if self.output_net.casefold() == self.reference_net.casefold():
            raise ValueError("Regulator output and reference nets must differ")
        if self.minimum_feedback_reference_voltage_v > self.maximum_feedback_reference_voltage_v:
            raise ValueError("Regulator feedback-reference voltage range is reversed")
        if self.minimum_target_output_voltage_v > self.maximum_target_output_voltage_v:
            raise ValueError("Regulator target output voltage range is reversed")
        if (self.upper_resistor.tolerance_percent is None) != (
            self.lower_resistor.tolerance_percent is None
        ):
            raise ValueError("Both regulator divider resistors require tolerance bounds")
        return self


class RegulatorFeedbackMap(StrictModel):
    """Project-authored scope for deterministic adjustable-regulator checks."""

    basis: NonEmptyText
    regulators: Annotated[tuple[RegulatorFeedbackRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_regulators_and_components(self) -> RegulatorFeedbackMap:
        if len({item.id.casefold() for item in self.regulators}) != len(self.regulators):
            raise ValueError("Regulator feedback IDs must be unique")
        all_components = [
            reference.casefold()
            for item in self.regulators
            for reference in (
                item.regulator_reference,
                item.upper_resistor.reference,
                item.lower_resistor.reference,
            )
        ]
        if len(set(all_components)) != len(all_components):
            raise ValueError("A component can belong to only one regulator feedback map")
        return self
