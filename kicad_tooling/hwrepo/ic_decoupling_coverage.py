"""Find explicitly named supply pins omitted from a configured IC decoupling map."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_identity import power_function_key
from .ic_decoupling_models import IcDecouplingMap
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class UnmappedIcSupplyPin:
    """One native supply pin on a mapped IC that needs a project decision."""

    reference: str
    pin: str
    function: str
    reason: str = "No matching requirement or exclusion"


def unmapped_ic_decoupling_pins(
    observed: NetlistContract, mapping: IcDecouplingMap | None
) -> tuple[UnmappedIcSupplyPin, ...]:
    """Inspect mapped fitted ICs for named native power inputs without a decision.

    A recognized name is a review clue. It does not establish a decoupling need.
    """
    if mapping is None:
        return ()
    mapped = {item.power_pin.casefold() for item in mapping.requirements}
    exclusions = {item.pin.casefold(): item.expected_function for item in mapping.excluded_pins}
    references = {item.ic_reference for item in mapping.requirements}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    found: list[UnmappedIcSupplyPin] = []
    for reference in sorted(references, key=str.casefold):
        if reference.casefold() in dnp:
            continue
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if inventory is None:
            continue
        for number in sorted(inventory, key=str.casefold):
            pin = f"{reference}.{number}"
            if pin.casefold() in mapped:
                continue
            kind = lookup_unique_casefold(observed.pin_electrical_types, pin)
            function = lookup_unique_casefold(observed.pin_functions, pin)
            if kind is None or kind.casefold() != "power_in" or function is None:
                continue
            if exclusions.get(pin.casefold()) == function:
                continue
            # Numbered supply functions such as VDD1 retain their base role.
            base = re.sub(r"[0-9]+$", "", function)
            if power_function_key(function) is None and power_function_key(base) is None:
                continue
            found.append(UnmappedIcSupplyPin(reference, pin, function))
    for exclusion in mapping.excluded_pins:
        pin = exclusion.pin
        reference, _, number = pin.rpartition(".")
        if reference.casefold() in dnp:
            continue
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        function = lookup_unique_casefold(observed.pin_functions, pin)
        kind = lookup_unique_casefold(observed.pin_electrical_types, pin)
        present = inventory is not None and number.casefold() in {n.casefold() for n in inventory}
        if (
            not present
            or function != exclusion.expected_function
            or kind is None
            or kind.casefold() != "power_in"
        ):
            found = [item for item in found if item.pin.casefold() != pin.casefold()]
            found.append(
                UnmappedIcSupplyPin(
                    reference,
                    pin,
                    function or "missing",
                    "Reviewed exclusion no longer matches the native pin inventory or function",
                )
            )
    return tuple(sorted(found, key=lambda item: item.pin.casefold()))
