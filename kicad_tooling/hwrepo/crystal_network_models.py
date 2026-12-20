"""Project-authored crystal-network requirements and native coverage records."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .crystal_drive_level import CrystalDriveLevel, crystal_drive_issue, crystal_drive_power
from .crystal_load_calculation import crystal_load_bounds
from .crystal_startup_margin import (
    CrystalStartupMargin,
    crystal_startup_margin_issue,
    crystal_startup_margin_ratio,
)
from .model_primitives import (
    CapacitancePf,
    Digest,
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCapacitancePf,
    NonNegativeMeasure,
    Reference,
    StrictModel,
)
from .native_pin_identity import is_native_pin_reference, native_pin_key


class CrystalLoadCapRequirement(StrictModel):
    """Exact identity, pins, and accepted nominal value for one crystal load capacitor."""

    reference: Identifier
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_part_id: Identifier | None = None
    signal_pin: Reference
    reference_pin: Reference
    oscillator_node: Literal["input", "output"] | None = None
    minimum_nominal_capacitance_pf: CapacitancePf
    maximum_nominal_capacitance_pf: CapacitancePf
    tolerance_percent: Annotated[float, Field(gt=0, lt=100, allow_inf_nan=False)] | None = None
    tolerance_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def exact_component_pins_and_range(self) -> CrystalLoadCapRequirement:
        if (self.tolerance_percent is None) != (self.tolerance_basis is None):
            raise ValueError("Crystal load capacitor tolerance and basis must be supplied together")
        if any(
            not is_native_pin_reference(pin) or native_pin_key(pin)[0] != self.reference.casefold()
            for pin in (self.signal_pin, self.reference_pin)
        ):
            raise ValueError("Crystal load-capacitor pins must belong to the declared component")
        if native_pin_key(self.signal_pin) == native_pin_key(self.reference_pin):
            raise ValueError("Crystal load-capacitor signal and reference pins must differ")
        if self.minimum_nominal_capacitance_pf > self.maximum_nominal_capacitance_pf:
            raise ValueError("Crystal load-capacitor nominal capacitance range is reversed")
        return self


class CrystalNetworkRequirement(StrictModel):
    """Reviewed Pierce crystal topology and nominal effective-load requirement."""

    oscillator_reference: Identifier
    expected_oscillator_value: NonEmptyText
    expected_oscillator_symbol: NonEmptyText
    expected_oscillator_footprint: NonEmptyText
    expected_oscillator_part_id: Identifier | None = None
    oscillator_input_pin: Reference
    oscillator_output_pin: Reference
    expected_oscillator_input_function: NonEmptyText | None = None
    expected_oscillator_output_function: NonEmptyText | None = None
    resonator_reference: Identifier
    expected_resonator_value: NonEmptyText
    expected_resonator_symbol: NonEmptyText
    expected_resonator_footprint: NonEmptyText
    expected_resonator_part_id: Identifier | None = None
    resonator_input_pin: Reference
    resonator_output_pin: Reference
    load_capacitors: Annotated[
        tuple[CrystalLoadCapRequirement, ...], Field(min_length=2, max_length=2)
    ]
    reference_net: NetName
    minimum_target_load_pf: CapacitancePf
    maximum_target_load_pf: CapacitancePf
    minimum_stray_capacitance_pf: NonNegativeCapacitancePf
    maximum_stray_capacitance_pf: NonNegativeCapacitancePf
    drive_level: CrystalDriveLevel | None = None
    startup_margin: CrystalStartupMargin | None = None
    basis: NonEmptyText

    @model_validator(mode="after")
    def unique_roles_and_ordered_ranges(self) -> CrystalNetworkRequirement:
        if (self.expected_oscillator_input_function is None) != (
            self.expected_oscillator_output_function is None
        ):
            raise ValueError("Crystal oscillator functions must be supplied together")
        if self.oscillator_reference.casefold() == self.resonator_reference.casefold():
            raise ValueError("Crystal oscillator and resonator references must differ")
        if native_pin_key(self.oscillator_input_pin) == native_pin_key(self.oscillator_output_pin):
            raise ValueError("Crystal oscillator input and output pins must differ")
        if native_pin_key(self.resonator_input_pin) == native_pin_key(self.resonator_output_pin):
            raise ValueError("Crystal resonator pins must differ")
        pins = (
            self.oscillator_input_pin,
            self.oscillator_output_pin,
            self.resonator_input_pin,
            self.resonator_output_pin,
            *(pin for cap in self.load_capacitors for pin in (cap.signal_pin, cap.reference_pin)),
        )
        if any(not is_native_pin_reference(pin) for pin in pins) or len(
            {native_pin_key(pin) for pin in pins}
        ) != len(pins):
            raise ValueError("Crystal network pin mappings must be unique")
        if any(
            not pin.casefold().startswith(f"{self.oscillator_reference}.".casefold())
            for pin in (self.oscillator_input_pin, self.oscillator_output_pin)
        ):
            raise ValueError("Crystal oscillator pins must belong to the declared oscillator")
        if any(
            not pin.casefold().startswith(f"{self.resonator_reference}.".casefold())
            for pin in (self.resonator_input_pin, self.resonator_output_pin)
        ):
            raise ValueError("Crystal resonator pins must belong to the declared resonator")
        references = (
            self.oscillator_reference,
            self.resonator_reference,
            *(item.reference for item in self.load_capacitors),
        )
        if len({reference.casefold() for reference in references}) != len(references):
            raise ValueError("Crystal network component references must be unique")
        if self.minimum_target_load_pf > self.maximum_target_load_pf:
            raise ValueError("Crystal target load capacitance range is reversed")
        if self.minimum_stray_capacitance_pf > self.maximum_stray_capacitance_pf:
            raise ValueError("Crystal stray capacitance range is reversed")
        if (self.load_capacitors[0].tolerance_percent is None) != (
            self.load_capacitors[1].tolerance_percent is None
        ):
            raise ValueError("Both crystal load capacitor tolerances must be supplied together")
        nodes = tuple(cap.oscillator_node for cap in self.load_capacitors)
        if any(node is not None for node in nodes) and set(nodes) != {"input", "output"}:
            raise ValueError("Crystal load capacitor nodes must identify input and output together")
        return self


class CrystalNetworkMap(StrictModel):
    """Project-authored scope for deterministic crystal load-network checks."""

    basis: NonEmptyText
    networks: Annotated[tuple[CrystalNetworkRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_network_references(self) -> CrystalNetworkMap:
        references = [item.oscillator_reference.casefold() for item in self.networks]
        if len(set(references)) != len(references):
            raise ValueError("Crystal network oscillator references must be unique")
        all_components = [
            reference.casefold()
            for item in self.networks
            for reference in (
                item.oscillator_reference,
                item.resonator_reference,
                *(cap.reference for cap in item.load_capacitors),
            )
        ]
        if len(set(all_components)) != len(all_components):
            raise ValueError("A component can belong to only one mapped crystal network")
        return self


class CrystalNetworkCoverageEntry(StrictModel):
    """One mapped oscillator network compared with native netlist assignments."""

    oscillator_reference: Identifier
    resonator_reference: Identifier
    load_capacitor_references: tuple[Identifier, ...]
    status: Literal["COMPLETE", "INCOMPLETE", "OUT_OF_RANGE"]
    target_minimum_load_pf: CapacitancePf
    target_maximum_load_pf: CapacitancePf
    minimum_stray_capacitance_pf: NonNegativeCapacitancePf
    maximum_stray_capacitance_pf: NonNegativeCapacitancePf
    startup_margin: CrystalStartupMargin | None = None
    calculated_startup_margin_ratio: ElectricalPositive | None = None
    drive_level: CrystalDriveLevel | None = None
    calculated_drive_power_w: NonNegativeMeasure | None = None
    basis: NonEmptyText
    extra_capacitor_references: tuple[Identifier, ...] = ()
    extra_capacitor_pin_nets: Mapping[Identifier, tuple[NonEmptyText, ...]] = Field(
        default_factory=dict
    )
    formula: Literal["C1*C2/(C1+C2) + Cstray"] = "C1*C2/(C1+C2) + Cstray"
    node_nets: Mapping[Reference, tuple[NetName, ...]] = Field(default_factory=dict)
    capacitance_pf: Mapping[Identifier, CapacitancePf] = Field(default_factory=dict)
    calculated_minimum_load_pf: CapacitancePf | None = None
    calculated_maximum_load_pf: CapacitancePf | None = None
    exact_capacitance_pf: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    capacitor_tolerance_percent: Mapping[Identifier, ElectricalPositive] = Field(
        default_factory=dict
    )
    capacitor_tolerance_basis: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    capacitor_oscillator_nodes: Mapping[Identifier, Literal["input", "output"]] = Field(
        default_factory=dict
    )
    expected_part_ids: Mapping[Identifier, Identifier] = Field(default_factory=dict)
    observed_part_ids: Mapping[Identifier, Identifier] = Field(default_factory=dict)
    expected_oscillator_functions: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)
    observed_oscillator_functions: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def load_evidence_matches(self) -> CrystalNetworkCoverageEntry:
        references = self.load_capacitor_references
        if len(references) != 2 or len({ref.casefold() for ref in references}) != 2:
            raise ValueError("Crystal load evidence requires two distinct capacitor references")
        if set(self.exact_capacitance_pf) != set(self.capacitance_pf):
            raise ValueError("Crystal load evidence requires exact capacitor values")
        if not set(self.capacitance_pf) <= set(references):
            raise ValueError("Crystal load evidence contains an unmapped capacitor")
        values: dict[str, Fraction] = {}
        for reference, spelling in self.exact_capacitance_pf.items():
            if len(spelling) > 160:
                raise ValueError("Crystal load capacitance exceeds supported precision")
            try:
                decimal = Decimal(spelling)
                if not decimal.is_finite() or decimal <= 0 or abs(decimal.adjusted()) > 160:
                    raise ValueError("Invalid exact crystal load capacitance")
                value = Fraction(decimal)
                if float(value) != self.capacitance_pf[reference]:
                    raise ValueError("Crystal load capacitance must match its exact value")
            except (InvalidOperation, OverflowError) as exc:
                raise ValueError("Invalid exact crystal load capacitance") from exc
            values[reference] = value
        tolerances = self.capacitor_tolerance_percent
        if not set(tolerances) <= set(references) or set(tolerances) != set(
            self.capacitor_tolerance_basis
        ):
            raise ValueError("Crystal load tolerance evidence must match its reviewed basis")
        if tolerances and (
            set(tolerances) != set(references) or any(v >= 100 for v in tolerances.values())
        ):
            raise ValueError("Crystal load tolerances must cover both capacitors and be below 100%")
        low, high = self.calculated_minimum_load_pf, self.calculated_maximum_load_pf
        if len(values) != 2:
            if low is not None or high is not None or self.status == "COMPLETE":
                raise ValueError("Crystal load calculation requires both exact capacitor values")
            return self
        expected = crystal_load_bounds(
            (values[references[0]], values[references[1]]),
            (tolerances.get(references[0]), tolerances.get(references[1])),
            (self.minimum_stray_capacitance_pf, self.maximum_stray_capacitance_pf),
        )
        if (low, high) != tuple(float(value) for value in expected):
            raise ValueError("Crystal load calculation must match retained capacitor evidence")
        if self.status == "COMPLETE" and (
            expected[0] < Fraction(str(self.target_minimum_load_pf))
            or expected[1] > Fraction(str(self.target_maximum_load_pf))
        ):
            raise ValueError("Complete crystal load coverage must meet the reviewed target")
        return self

    @model_validator(mode="after")
    def startup_evidence_matches(self) -> CrystalNetworkCoverageEntry:
        if self.drive_level is None:
            if self.calculated_drive_power_w is not None:
                raise ValueError("Crystal drive power requires reviewed bounds")
        elif self.calculated_drive_power_w is not None:
            if self.calculated_drive_power_w != float(crystal_drive_power(self.drive_level)):
                raise ValueError("Crystal drive power must match reviewed bounds")
        elif self.status == "COMPLETE":
            raise ValueError("Complete crystal drive coverage requires calculated power")
        if (
            self.status == "COMPLETE"
            and self.drive_level is not None
            and crystal_drive_issue(self.drive_level)
        ):
            raise ValueError("Complete crystal drive coverage must meet the reviewed allowance")
        if self.startup_margin is None:
            if self.calculated_startup_margin_ratio is not None:
                raise ValueError("Crystal startup ratio requires reviewed bounds")
        elif self.calculated_startup_margin_ratio is not None:
            if self.calculated_startup_margin_ratio != float(
                crystal_startup_margin_ratio(self.startup_margin)
            ):
                raise ValueError("Crystal startup ratio must match reviewed bounds")
        elif self.status == "COMPLETE":
            raise ValueError("Complete crystal startup coverage requires a ratio")
        if (
            self.status == "COMPLETE"
            and self.startup_margin is not None
            and crystal_startup_margin_issue(self.startup_margin)
        ):
            raise ValueError("Complete crystal startup coverage must meet the reviewed margin")
        return self


class CrystalNetworkCoverageReport(StrictModel):
    """Coverage of authored crystal load-network requirements against native evidence."""

    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = "NOT_REQUESTED"
    scope: NonEmptyText = (
        "Only explicitly mapped Pierce networks are compared. The nominal load estimate does "
        "not establish oscillator startup, frequency accuracy, drive level, ESR margin, "
        "parasitics, layout quality, or environmental performance."
    )
    netlist_sha256: Digest | None = None
    entries: tuple[CrystalNetworkCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_configured(self) -> CrystalNetworkCoverageReport:
        if self.status == "NOT_REQUESTED" and self.entries:
            raise ValueError("Not-requested crystal network coverage cannot contain entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and self.netlist_sha256 is None:
            raise ValueError("Configured crystal network coverage must bind a native netlist hash")
        if self.status in {"COMPLETE", "INCOMPLETE"}:
            has_incomplete_entry = any(entry.status == "INCOMPLETE" for entry in self.entries)
            status_matches_entries = (
                bool(self.entries) and not has_incomplete_entry
                if self.status == "COMPLETE"
                else has_incomplete_entry
            )
            if not status_matches_entries:
                raise ValueError("Crystal network coverage status must match its entries")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked crystal network coverage must explain the evidence gap")
        return self
