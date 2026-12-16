"""Identify recognized capacitor branches outside the divider acquisition model."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract


def unmodeled_divider_capacitors(
    input_net: str, observed: NetlistContract, pins_by_net: Mapping[str, AbstractSet[str]]
) -> tuple[str, ...]:
    """Return fitted two pin capacitor symbols touching the mapped input net."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    found: list[str] = []
    for reference, symbol in sorted(
        observed.component_symbols.items(), key=lambda item: item[0].casefold()
    ):
        if reference.casefold() in dnp or not is_capacitor_symbol(symbol):
            continue
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if inventory is None or len(inventory) != 2:
            continue
        if any(
            input_net.casefold()
            in {net.casefold() for net in pins_by_net.get(f"{reference}.{number}".casefold(), ())}
            for number in inventory
        ):
            found.append(reference)
    return tuple(found)
