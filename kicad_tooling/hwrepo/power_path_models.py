"""Typed power path contract records."""

from __future__ import annotations

import hashlib
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .component_diode_symbols import SUPPORTED_TWO_TERMINAL_DIODE_SYMBOLS
from .model_primitives import Digest, Identifier, NetName, NonEmptyText, Reference, StrictModel
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .power_path_map_consistency import validate_power_path_inventory
from .resistor_tolerance_models import ResistorTolerance, validate_resistor_tolerances


class PowerPathEndpointRequirement(StrictModel):
    """One exact endpoint in a project-authored series power-path map."""

    reference: Identifier
    pin: Reference
    symbol: NonEmptyText
    footprint: NonEmptyText
    net: NetName
    role: Literal["endpoint", "current_controlled_sink"] = "endpoint"
    part_id: Identifier | None = None
    pin_function: NonEmptyText | None = None
    pin_electrical_type: NonEmptyText | None = None
    value: NonEmptyText | None = None

    @model_validator(mode="after")
    def endpoint_pin_belongs_to_component(self) -> PowerPathEndpointRequirement:
        if (
            not is_native_pin_reference(self.pin)
            or self.pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
        ):
            raise ValueError("Power-path endpoint pin must belong to its declared component")
        exact_signature = (self.part_id, self.pin_function, self.pin_electrical_type)
        if any(item is not None for item in exact_signature) and not all(
            item is not None for item in exact_signature
        ):
            raise ValueError(
                "Power-path endpoint part ID, pin function, and electrical type must be supplied together"
            )
        if self.role == "current_controlled_sink":
            electrical_type = self.pin_electrical_type
            if self.part_id is None or self.pin_function is None or electrical_type is None:
                raise ValueError(
                    "A current-controlled sink endpoint requires exact part ID, pin function, "
                    "and electrical type evidence"
                )
            if electrical_type.casefold() not in {
                "output",
                "bidirectional",
                "tri_state",
                "open_collector",
                "open_emitter",
                "open_drain",
            }:
                raise ValueError(
                    "A current-controlled sink endpoint requires an output-capable native pin type"
                )
        return self


class PowerPathElementRequirement(StrictModel):
    """One fitted two-terminal component required between adjacent power nets."""

    reference: Identifier
    symbol: NonEmptyText
    footprint: NonEmptyText
    side_a_pin: Reference
    side_b_pin: Reference
    side_a_net: NetName
    side_b_net: NetName
    value: NonEmptyText | None = None
    part_id: Identifier | None = None
    side_a_function: NonEmptyText | None = None
    side_b_function: NonEmptyText | None = None
    side_a_electrical_type: NonEmptyText | None = None
    side_b_electrical_type: NonEmptyText | None = None
    entry_diode_role: Literal["anode", "cathode"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def valid_component_sides(self) -> PowerPathElementRequirement:
        if self.entry_diode_role is not None and self.symbol.casefold() not in (
            SUPPORTED_TWO_TERMINAL_DIODE_SYMBOLS
        ):
            raise ValueError("Diode direction requires a supported two-terminal diode symbol")
        for pin in (self.side_a_pin, self.side_b_pin):
            if (
                not is_native_pin_reference(pin)
                or pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
            ):
                raise ValueError("Power-path component pins must belong to the declared component")
        if native_pin_key(self.side_a_pin) == native_pin_key(self.side_b_pin):
            raise ValueError("Power-path component sides must use distinct pins")
        if self.side_a_net == self.side_b_net:
            raise ValueError("Power-path component sides must span distinct nets")
        return self


class PowerPathRequirement(StrictModel):
    """Exact ordered netlist membership for a required, component-mediated path."""

    id: Identifier
    basis: NonEmptyText
    start: PowerPathEndpointRequirement
    end: PowerPathEndpointRequirement
    elements: Annotated[tuple[PowerPathElementRequirement, ...], Field(min_length=1)]
    require_pcb_copper: bool = Field(default=False, exclude_if=lambda value: not value)
    review_reverse_diode_bypass: bool = Field(default=False, exclude_if=lambda value: not value)
    review_parallel_diodes: bool = Field(default=False, exclude_if=lambda value: not value)
    forbidden_bypass_references: tuple[Identifier, ...] = ()
    review_low_resistance_bypass: bool = False
    low_resistance_bypass_max_parts: Annotated[int, Field(ge=1, le=3)] = 1
    low_resistance_bypass_max_ohms: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 1.0
    low_resistance_bypass_parallel_direct: bool = Field(
        default=False, exclude_if=lambda value: not value
    )

    low_resistance_bypass_parallel_chains: bool = Field(
        default=False, exclude_if=lambda value: not value
    )

    low_resistance_bypass_tolerance_fraction: Annotated[
        float | None, Field(ge=0, lt=1, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    low_resistance_bypass_tolerance_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    low_resistance_bypass_max_terminal_voltage_v: Annotated[
        float | None, Field(ge=0, allow_inf_nan=False, exclude_if=lambda value: value is None)
    ] = None
    low_resistance_bypass_voltage_basis: NonEmptyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    low_resistance_bypass_resistor_tolerances: tuple[ResistorTolerance, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )

    @model_validator(mode="after")
    def continuous_unique_path(self) -> PowerPathRequirement:
        if self.low_resistance_bypass_parallel_direct and (
            not self.review_low_resistance_bypass or self.low_resistance_bypass_max_parts != 1
        ):
            raise ValueError("Parallel bypass review requires enabled direct-only scope")
        if self.low_resistance_bypass_parallel_chains and (
            not self.review_low_resistance_bypass
            or self.low_resistance_bypass_parallel_direct
            or self.low_resistance_bypass_max_parts < 2
        ):
            raise ValueError(
                "Parallel chains require enabled review and at least two parts, without direct mode"
            )
        if (self.low_resistance_bypass_tolerance_fraction is None) != (
            self.low_resistance_bypass_tolerance_basis is None
        ):
            raise ValueError("Parallel tolerance requires a fraction and basis")
        if self.low_resistance_bypass_tolerance_fraction is not None and not (
            self.low_resistance_bypass_parallel_direct or self.low_resistance_bypass_parallel_chains
        ):
            raise ValueError("Parallel tolerance requires a parallel screen")
        if (self.low_resistance_bypass_max_terminal_voltage_v is None) != (
            self.low_resistance_bypass_voltage_basis is None
        ):
            raise ValueError("Terminal voltage requires a basis")
        if self.low_resistance_bypass_max_terminal_voltage_v is not None and not (
            self.low_resistance_bypass_parallel_chains
            and self.low_resistance_bypass_resistor_tolerances
        ):
            raise ValueError("Terminal voltage requires individual parallel resistor tolerances")
        validate_resistor_tolerances(self.low_resistance_bypass_resistor_tolerances)
        if self.low_resistance_bypass_resistor_tolerances and (
            not self.low_resistance_bypass_parallel_chains
            or self.low_resistance_bypass_tolerance_fraction is not None
        ):
            raise ValueError(
                "Individual tolerances require parallel chains without uniform tolerance"
            )
        if (self.review_parallel_diodes or self.review_reverse_diode_bypass) and not any(
            element.entry_diode_role is not None for element in self.elements
        ):
            raise ValueError("Parallel diode review requires a mapped diode direction")
        if self.start.role == "current_controlled_sink":
            raise ValueError("A current-controlled sink must terminate a mapped power path")
        if native_pin_key(self.start.pin) == native_pin_key(self.end.pin):
            raise ValueError("Power-path endpoint pins must be distinct")
        if self.start.net == self.end.net:
            raise ValueError("A mapped series power path must span distinct endpoint nets")
        references = [
            self.start.reference.casefold(),
            self.end.reference.casefold(),
            *(item.reference.casefold() for item in self.elements),
        ]
        if len(set(references)) != len(references):
            raise ValueError("Power-path component references must be unique within a path")
        forbidden = tuple(reference.casefold() for reference in self.forbidden_bypass_references)
        if len(set(forbidden)) != len(forbidden) or set(forbidden) & set(references):
            raise ValueError("Forbidden bypass references must be unique and outside the path")
        pins = [
            native_pin_key(self.start.pin),
            native_pin_key(self.end.pin),
            *(
                native_pin_key(pin)
                for item in self.elements
                for pin in (item.side_a_pin, item.side_b_pin)
            ),
        ]
        if len(set(pins)) != len(pins):
            raise ValueError("Power-path endpoint and element pins must be unique")
        nets = [self.start.net]
        expected_net = self.start.net
        for element in self.elements:
            if element.side_a_net != expected_net:
                raise ValueError("Power-path elements must form one ordered net chain")
            expected_net = element.side_b_net
            nets.append(expected_net)
        if expected_net != self.end.net:
            raise ValueError("Power-path elements must end on the declared endpoint net")
        if len(set(nets)) != len(nets):
            raise ValueError("Power-path nets must not repeat")
        return self


class PowerPathMap(StrictModel):
    """Project-authored exact identity and pin/net map for required power paths."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    paths: Annotated[tuple[PowerPathRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_path_ids(self) -> PowerPathMap:
        if len({item.id.casefold() for item in self.paths}) != len(self.paths):
            raise ValueError("Power-path IDs must be unique")
        validate_power_path_inventory(self.paths)
        return self


def power_path_map_sha256(power_path_map: PowerPathMap) -> Digest:
    """Return the canonical digest used to bind power-path reports and findings."""
    # Preserve the existing digest for maps without optional element identities.
    exclude = {
        "paths": {
            path_index: {
                **({"review_parallel_diodes": True} if not path.review_parallel_diodes else {}),
                **(
                    {"forbidden_bypass_references": True}
                    if not path.forbidden_bypass_references
                    else {}
                ),
                **(
                    {"review_low_resistance_bypass": True}
                    if not path.review_low_resistance_bypass
                    else {}
                ),
                **(
                    {"low_resistance_bypass_max_parts": True}
                    if path.low_resistance_bypass_max_parts == 1
                    else {}
                ),
                **(
                    {"low_resistance_bypass_parallel_direct": True}
                    if not path.low_resistance_bypass_parallel_direct
                    else {}
                ),
                **(
                    {"low_resistance_bypass_parallel_chains": True}
                    if not path.low_resistance_bypass_parallel_chains
                    else {}
                ),
                **(
                    {"low_resistance_bypass_max_terminal_voltage_v": True}
                    if path.low_resistance_bypass_max_terminal_voltage_v is None
                    else {}
                ),
                **(
                    {"low_resistance_bypass_voltage_basis": True}
                    if path.low_resistance_bypass_voltage_basis is None
                    else {}
                ),
                **(
                    {"low_resistance_bypass_resistor_tolerances": True}
                    if not path.low_resistance_bypass_resistor_tolerances
                    else {}
                ),
                **(
                    {"low_resistance_bypass_tolerance_fraction": True}
                    if path.low_resistance_bypass_tolerance_fraction is None
                    else {}
                ),
                **(
                    {"low_resistance_bypass_tolerance_basis": True}
                    if path.low_resistance_bypass_tolerance_basis is None
                    else {}
                ),
                **(
                    {"low_resistance_bypass_max_ohms": True}
                    if path.low_resistance_bypass_max_ohms == 1.0
                    else {}
                ),
                **({"start": {"value"}} if path.start.value is None else {}),
                **({"end": {"value"}} if path.end.value is None else {}),
                "elements": {
                    element_index: {
                        field
                        for field in (
                            "value",
                            "entry_diode_role",
                            "part_id",
                            "side_a_function",
                            "side_b_function",
                            "side_a_electrical_type",
                            "side_b_electrical_type",
                        )
                        if getattr(element, field) is None
                    }
                    for element_index, element in enumerate(path.elements)
                },
            }
            for path_index, path in enumerate(power_path_map.paths)
        }
    }
    return hashlib.sha256(
        power_path_map.model_dump_json(exclude=exclude).encode("utf-8")
    ).hexdigest()
