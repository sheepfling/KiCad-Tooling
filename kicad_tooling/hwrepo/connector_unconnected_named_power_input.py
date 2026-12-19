"""Review open connector power-input pins with meaningful custom functions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import (
    connector_candidate_references,
    is_named_supply_function,
    is_return_function,
    is_shield_function,
    pin_function_is_generic,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins

RULE_ID: Literal["connector.unconnected_named_power_input"] = (
    "connector.unconnected_named_power_input"
)


@dataclass(frozen=True, slots=True)
class UnconnectedNamedPowerInputPin:
    """One native, fitted connector input pin with a meaningful function and no net."""

    pin: str
    symbol: str
    function: str
    electrical_type: Literal["power_in"] = "power_in"


@dataclass(frozen=True, slots=True)
class UnconnectedNamedPowerInputEvidence:
    """A custom-function power-input observation replayable against its netlist."""

    observed: NetlistContract
    declared_connector_references: tuple[str, ...]
    excluded_pins: frozenset[str]
    pin: UnconnectedNamedPowerInputPin

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "declared_connector_references",
            tuple(self.declared_connector_references),
        )
        object.__setattr__(self, "excluded_pins", frozenset(self.excluded_pins))
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the candidate pin to be returned by the current source predicate."""
        if self.pin not in unconnected_named_power_input_connector_pins(
            self.observed,
            self.declared_connector_references,
            excluded_pins=self.excluded_pins,
        ):
            raise ValueError("Named power-input evidence must match the current native netlist")


@dataclass(frozen=True, slots=True)
class UnconnectedNamedPowerInputCandidate(Candidate):
    """One review cue retaining its exact native pin record and source netlist."""

    source_evidence: UnconnectedNamedPowerInputEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UnconnectedNamedPowerInputEvidence,
    ) -> UnconnectedNamedPowerInputCandidate:
        pin = source_evidence.pin
        return cls(
            rule_id=RULE_ID,
            subject=f"{pin.pin}: named native power-input pin is unassigned",
            message=(
                "KiCad classifies this fitted connector contact as power_in and gives it a "
                "meaningful native function, but the exported netlist assigns it to no net. "
                "Review the approved connector pinout to decide whether it is intentionally "
                "open or whether a supply connection is missing; the function name and "
                "electrical type do not establish a required connection."
            ),
            evidence={
                "symbol": (pin.symbol,),
                "native_pin_function": (pin.function,),
                "pin_electrical_type": (pin.electrical_type,),
                pin.pin: (),
            },
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        self.source_evidence.validate_current_source()
        pin = self.source_evidence.pin
        expected = {
            "rule_id": RULE_ID,
            "subject": f"{pin.pin}: named native power-input pin is unassigned",
            "message": (
                "KiCad classifies this fitted connector contact as power_in and gives it a "
                "meaningful native function, but the exported netlist assigns it to no net. "
                "Review the approved connector pinout to decide whether it is intentionally "
                "open or whether a supply connection is missing; the function name and "
                "electrical type do not establish a required connection."
            ),
            "evidence": {
                "symbol": (pin.symbol,),
                "native_pin_function": (pin.function,),
                "pin_electrical_type": (pin.electrical_type,),
                pin.pin: (),
            },
        }
        if (self.rule_id, self.subject, self.message, self.evidence) != (
            expected["rule_id"],
            expected["subject"],
            expected["message"],
            expected["evidence"],
        ):
            raise ValueError("Named power-input candidate must match its typed source projection")


def unconnected_named_power_input_connector_pins(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
    *,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedNamedPowerInputPin, ...]:
    """Find fitted, inventoried connector ``power_in`` pins missed by named/generic checks.

    Native ``power_in`` metadata provides the role. Meaningful custom functions are
    considered only when the pin is open and is not already classified as a supply,
    return, or shield by the existing connector checks. This function does not decide
    whether an open contact is intentional.
    """
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    connected_pins = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    connected_pins.difference_update(native_open_pins(observed))
    excluded = {pin.casefold() for pin in excluded_pins}
    results: list[UnconnectedNamedPowerInputPin] = []
    symbols_by_reference = casefolded_unique_index(observed.component_symbols)
    inventories_by_reference = casefolded_unique_index(observed.component_pin_numbers)
    functions_by_pin = casefolded_unique_index(observed.pin_functions)
    types_by_pin = casefolded_unique_index(observed.pin_electrical_types)

    for pin, electrical_type in sorted(observed.pin_electrical_types.items()):
        reference, separator, pin_number = pin.rpartition(".")
        reference_key = reference.casefold()
        symbol = symbols_by_reference.get(reference_key)
        inventory = inventories_by_reference.get(reference_key)
        function = functions_by_pin.get(pin.casefold())
        if (
            not separator
            or types_by_pin.get(pin.casefold()) != electrical_type
            or electrical_type.strip().casefold() != "power_in"
            or reference_key not in connector_references
            or reference_key in dnp_references
            or pin.casefold() in connected_pins
            or pin.casefold() in excluded
            or symbol is None
            or inventory is None
            or pin_number.casefold() not in {number.casefold() for number in inventory}
            or not function
            or pin_function_is_generic(function)
            or is_named_supply_function(function)
            or is_return_function(function)
            or is_shield_function(function)
        ):
            continue
        results.append(
            UnconnectedNamedPowerInputPin(
                pin=pin,
                symbol=symbol,
                function=function,
            )
        )
    return tuple(results)


def unconnected_named_power_input_candidates(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
    *,
    excluded_pins: frozenset[str] = frozenset(),
) -> tuple[UnconnectedNamedPowerInputCandidate, ...]:
    """Build source-replayable candidates for unassigned custom-function power inputs."""
    return tuple(
        UnconnectedNamedPowerInputCandidate.from_source_evidence(
            UnconnectedNamedPowerInputEvidence(
                observed=observed,
                declared_connector_references=declared_connector_references,
                excluded_pins=excluded_pins,
                pin=pin,
            )
        )
        for pin in unconnected_named_power_input_connector_pins(
            observed,
            declared_connector_references,
            excluded_pins=excluded_pins,
        )
    )
