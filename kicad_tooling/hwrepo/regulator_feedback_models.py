"""Typed project requirements for regulator feedback checks."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import Field, field_serializer, field_validator, model_validator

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

RegulatorResistorTolerancePercent = Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)]


class RegulatorResistorTemperatureRequirement(StrictModel):
    """Project-authored TCR and resistor-body temperature bounds for one divider leg."""

    maximum_absolute_temperature_coefficient_ppm_per_c: NonNegativeMeasure
    minimum_resistor_temperature_c: FiniteMeasure
    maximum_resistor_temperature_c: FiniteMeasure
    reference_temperature_c: FiniteMeasure
    temperature_coefficient_basis: NonEmptyText
    resistor_temperature_basis: NonEmptyText

    @model_validator(mode="after")
    def ordered_temperature_range(self) -> RegulatorResistorTemperatureRequirement:
        if self.minimum_resistor_temperature_c > self.maximum_resistor_temperature_c:
            raise ValueError("Regulator resistor temperature range is reversed")
        delta = max(
            abs(self.minimum_resistor_temperature_c - self.reference_temperature_c),
            abs(self.maximum_resistor_temperature_c - self.reference_temperature_c),
        )
        fractional_change = (
            self.maximum_absolute_temperature_coefficient_ppm_per_c * delta / 1_000_000
        )
        if fractional_change >= 1:
            raise ValueError("Regulator resistor temperature bound permits non-positive resistance")
        return self


class RegulatorFeedbackCoverageEntry(StrictModel):
    """One authored adjustable-regulator divider compared with native netlist evidence."""

    id: Identifier
    regulator_reference: Identifier
    status: Literal["COMPLETE", "INCOMPLETE", "OUT_OF_RANGE"]
    output_net: NetName
    reference_net: NetName
    feedback_net: NetName | None = None
    formula: Literal["Vref*(1+Rupper/Rlower)"] = "Vref*(1+Rupper/Rlower)"
    feedback_reference_minimum_v: ElectricalPositive
    feedback_reference_maximum_v: ElectricalPositive
    target_output_minimum_v: ElectricalPositive
    target_output_maximum_v: ElectricalPositive
    nominal_resistance_ohms: Mapping[Identifier, ElectricalPositive] = Field(default_factory=dict)
    maximum_tolerance_percent: Mapping[Identifier, RegulatorResistorTolerancePercent] = Field(
        default_factory=dict
    )
    tolerance_basis: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    calculated_output_minimum_v: ElectricalPositive | None = None
    calculated_output_maximum_v: ElectricalPositive | None = None
    calculated_tolerance_output_minimum_v: ElectricalPositive | None = None
    calculated_tolerance_output_maximum_v: ElectricalPositive | None = None
    resistor_temperature_requirements: Mapping[
        Identifier, RegulatorResistorTemperatureRequirement
    ] = Field(default_factory=dict)
    calculated_temperature_corner_output_minimum_v: ElectricalPositive | None = None
    calculated_temperature_corner_output_maximum_v: ElectricalPositive | None = None
    pin_nets: Mapping[Reference, tuple[NetName, ...]] = Field(default_factory=dict)
    basis: NonEmptyText
    issues: tuple[NonEmptyText, ...] = ()

    @field_validator("nominal_resistance_ohms")
    @classmethod
    def freeze_nominal_resistance_ohms(
        cls,
        values: Mapping[Identifier, ElectricalPositive],
    ) -> Mapping[Identifier, ElectricalPositive]:
        """Detach and freeze the measured nominal resistor values."""
        return MappingProxyType(dict(values))

    @field_validator("maximum_tolerance_percent")
    @classmethod
    def freeze_maximum_tolerance_percent(
        cls,
        values: Mapping[Identifier, RegulatorResistorTolerancePercent],
    ) -> Mapping[Identifier, RegulatorResistorTolerancePercent]:
        """Detach and freeze project-authored resistor tolerance bounds."""
        return MappingProxyType(dict(values))

    @field_validator("tolerance_basis")
    @classmethod
    def freeze_tolerance_basis(
        cls,
        values: Mapping[Identifier, NonEmptyText],
    ) -> Mapping[Identifier, NonEmptyText]:
        """Detach and freeze the source basis for resistor tolerance bounds."""
        return MappingProxyType(dict(values))

    @field_validator("resistor_temperature_requirements")
    @classmethod
    def freeze_resistor_temperature_requirements(
        cls,
        values: Mapping[Identifier, RegulatorResistorTemperatureRequirement],
    ) -> Mapping[Identifier, RegulatorResistorTemperatureRequirement]:
        """Detach and freeze the authored resistor temperature requirements."""
        return MappingProxyType(dict(values))

    @field_validator("pin_nets")
    @classmethod
    def freeze_pin_nets(
        cls,
        values: Mapping[Reference, tuple[NetName, ...]],
    ) -> Mapping[Reference, tuple[NetName, ...]]:
        """Detach and freeze native net assignments for regulator pins."""
        return MappingProxyType(dict(values))

    @field_serializer("nominal_resistance_ohms")
    def serialize_nominal_resistance_ohms(
        self,
        values: Mapping[Identifier, ElectricalPositive],
    ) -> dict[Identifier, ElectricalPositive]:
        """Keep ordinary mappings at the serialized model boundary."""
        return dict(values)

    @field_serializer("maximum_tolerance_percent")
    def serialize_maximum_tolerance_percent(
        self,
        values: Mapping[Identifier, RegulatorResistorTolerancePercent],
    ) -> dict[Identifier, RegulatorResistorTolerancePercent]:
        """Keep ordinary mappings at the serialized model boundary."""
        return dict(values)

    @field_serializer("tolerance_basis")
    def serialize_tolerance_basis(
        self,
        values: Mapping[Identifier, NonEmptyText],
    ) -> dict[Identifier, NonEmptyText]:
        """Keep ordinary mappings at the serialized model boundary."""
        return dict(values)

    @field_serializer("resistor_temperature_requirements")
    def serialize_resistor_temperature_requirements(
        self,
        values: Mapping[Identifier, RegulatorResistorTemperatureRequirement],
    ) -> dict[Identifier, RegulatorResistorTemperatureRequirement]:
        """Keep ordinary mappings at the serialized model boundary."""
        return dict(values)

    @field_serializer("pin_nets")
    def serialize_pin_nets(
        self,
        values: Mapping[Reference, tuple[NetName, ...]],
    ) -> dict[Reference, tuple[NetName, ...]]:
        """Keep ordinary mappings at the serialized model boundary."""
        return dict(values)

    @model_validator(mode="after")
    def tolerance_evidence_is_paired(self) -> RegulatorFeedbackCoverageEntry:
        if set(self.maximum_tolerance_percent) != set(self.tolerance_basis):
            raise ValueError("Regulator tolerance bounds must have matching source bases")
        has_tolerance_result = (
            self.calculated_tolerance_output_minimum_v is not None
            or self.calculated_tolerance_output_maximum_v is not None
        )
        if has_tolerance_result and not self.maximum_tolerance_percent:
            raise ValueError("Regulator tolerance results require authored tolerance bounds")
        if (self.calculated_tolerance_output_minimum_v is None) != (
            self.calculated_tolerance_output_maximum_v is None
        ):
            raise ValueError("Regulator tolerance output bounds must be supplied together")
        has_temperature_result = (
            self.calculated_temperature_corner_output_minimum_v is not None
            or self.calculated_temperature_corner_output_maximum_v is not None
        )
        if has_temperature_result and not self.resistor_temperature_requirements:
            raise ValueError("Regulator temperature results require authored temperature bounds")
        if (self.calculated_temperature_corner_output_minimum_v is None) != (
            self.calculated_temperature_corner_output_maximum_v is None
        ):
            raise ValueError("Regulator temperature output bounds must be supplied together")
        return self


class RegulatorFeedbackCoverageReport(StrictModel):
    """Coverage of authored regulator-feedback requirements against native evidence."""

    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = "NOT_REQUESTED"
    scope: NonEmptyText = (
        "Only explicitly mapped conventional two-resistor adjustable feedback dividers are "
        "checked. Resistor tolerance and linear temperature corners are included only when "
        "their independent bounds and bases are authored for both resistors. Neither estimate "
        "establishes stability, compensation, startup, load response, IC ratings, or PCB "
        "feedback routing."
    )
    map_sha256: Digest | None = None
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
    maximum_tolerance_percent: RegulatorResistorTolerancePercent | None = None
    tolerance_basis: NonEmptyText | None = None
    temperature: RegulatorResistorTemperatureRequirement | None = None

    @model_validator(mode="after")
    def local_distinct_pins_and_ordered_range(self) -> RegulatorDividerResistorRequirement:
        prefix = f"{self.reference}.".casefold()
        if any(not pin.casefold().startswith(prefix) for pin in (self.feedback_pin, self.rail_pin)):
            raise ValueError("Regulator divider pins must belong to their declared resistor")
        if self.feedback_pin.casefold() == self.rail_pin.casefold():
            raise ValueError("Regulator divider feedback and rail pins must differ")
        if self.minimum_nominal_resistance_ohms > self.maximum_nominal_resistance_ohms:
            raise ValueError("Regulator divider nominal resistance range is reversed")
        if (self.maximum_tolerance_percent is None) != (self.tolerance_basis is None):
            raise ValueError("Regulator resistor tolerance and its basis must be supplied together")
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
    basis: NonEmptyText

    @model_validator(mode="after")
    def conventional_divider_is_complete(self) -> RegulatorFeedbackRequirement:
        prefix = f"{self.regulator_reference}.".casefold()
        if any(
            not pin.casefold().startswith(prefix) for pin in (self.output_pin, self.feedback_pin)
        ):
            raise ValueError("Regulator output and feedback pins must belong to the regulator")
        if self.output_pin.casefold() == self.feedback_pin.casefold():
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
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Regulator feedback pin mappings must be unique")
        if self.output_net.casefold() == self.reference_net.casefold():
            raise ValueError("Regulator output and reference nets must differ")
        if self.minimum_feedback_reference_voltage_v > self.maximum_feedback_reference_voltage_v:
            raise ValueError("Regulator feedback-reference voltage range is reversed")
        if self.minimum_target_output_voltage_v > self.maximum_target_output_voltage_v:
            raise ValueError("Regulator target output voltage range is reversed")
        upper_has_tolerance = self.upper_resistor.maximum_tolerance_percent is not None
        lower_has_tolerance = self.lower_resistor.maximum_tolerance_percent is not None
        if upper_has_tolerance != lower_has_tolerance:
            raise ValueError("Both regulator divider resistor tolerance bounds must be supplied")
        upper_has_temperature = self.upper_resistor.temperature is not None
        lower_has_temperature = self.lower_resistor.temperature is not None
        if upper_has_temperature != lower_has_temperature:
            raise ValueError("Both regulator divider resistor temperature bounds must be supplied")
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
