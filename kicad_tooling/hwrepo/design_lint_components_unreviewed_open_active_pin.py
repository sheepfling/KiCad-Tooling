"""Review open named active pins on singleton integrated-circuit symbols."""

from __future__ import annotations

import re

from .connector_identity import (
    connector_candidate_references,
    has_meaningful_pin_function,
    is_return_function,
    is_shield_function,
    pin_function_is_generic,
    power_function_key,
)
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID = "component.unreviewed_open_named_active_pin"
_IC_REFERENCE = re.compile(r"^(?:U|IC)\d+$", re.IGNORECASE)
_ACTIVE_ELECTRICAL_TYPES = frozenset(
    {"input", "output", "bidirectional", "tri_state", "open_collector", "open_emitter"}
)


def unreviewed_open_named_active_pin_candidates(
    observed: NetlistContract,
    native_netlist_sha256: Digest | None,
    declared_connector_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Return opt-in review prompts for open named pins on singleton U/IC symbols.

    This intentionally excludes repeated native symbols, which have more
    specific peer-pin checks. Native pin role text remains a review cue only.
    """
    if native_netlist_sha256 is None:
        return ()

    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    component_references = {reference.casefold(): reference for reference in observed.components}
    symbols = {
        reference.casefold(): (reference, symbol)
        for reference, symbol in observed.component_symbols.items()
    }
    pin_numbers = {
        reference.casefold(): {pin.casefold() for pin in pins}
        for reference, pins in observed.component_pin_numbers.items()
    }
    symbol_counts: dict[str, int] = {}
    for reference_key, (reference, symbol) in symbols.items():
        if (
            reference_key in component_references
            and reference_key not in unpopulated
            and reference_key not in connector_references
        ):
            symbol_key = symbol.casefold()
            symbol_counts[symbol_key] = symbol_counts.get(symbol_key, 0) + 1

    assigned = {pin.casefold() for pins in observed.nets.values() for pin in pins}
    functions = {pin.casefold(): value for pin, value in observed.pin_functions.items()}
    candidates: list[Candidate] = []
    for pin, electrical_type in observed.pin_electrical_types.items():
        if "." not in pin:
            continue
        reference, number = pin.rsplit(".", 1)
        reference_key = reference.casefold()
        symbol_record = symbols.get(reference_key)
        function = functions.get(pin.casefold())
        type_key = electrical_type.strip().casefold()
        if (
            reference_key not in component_references
            or reference_key in connector_references
            or reference_key in unpopulated
            or not _IC_REFERENCE.fullmatch(reference)
            or symbol_record is None
            or symbol_counts.get(symbol_record[1].casefold()) != 1
            or number.casefold() not in pin_numbers.get(reference_key, set())
            or pin.casefold() in assigned
            or type_key not in _ACTIVE_ELECTRICAL_TYPES
            or function is None
            or not has_meaningful_pin_function(function)
            or pin_function_is_generic(function)
            or power_function_key(function) is not None
            or is_return_function(function)
            or is_shield_function(function)
        ):
            continue

        symbol_reference, symbol = symbol_record
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{pin}: open named active pin lacks a reviewed disposition",
                message=(
                    f"KiCad assigns this fitted {symbol_reference} pin the active electrical "
                    f"type {electrical_type!r} and function {function!r}, but the native "
                    "netlist has no net assignment. Review whether it is intentionally unused "
                    "or whether a connection or pinout disposition is missing. Native function "
                    "text does not prove the pin's board role, direction at an interface, or "
                    "required net; an exported netlist does not prove PCB copper continuity."
                ),
                evidence={
                    "component_pin": (pin,),
                    "native_symbol": (symbol,),
                    "native_electrical_type": (electrical_type,),
                    "native_symbol_function": (function,),
                    "assigned_nets": (),
                    "native_netlist_sha256": (native_netlist_sha256,),
                },
            )
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
