"""Identify recognized capacitor branches outside the divider acquisition model."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .capacitor_symbols import is_capacitor_symbol
from .netlist_contract_models import NetlistContract


def unmodeled_divider_capacitors(
    input_net: str, observed: NetlistContract, pins_by_net: Mapping[str, AbstractSet[str]]
) -> tuple[str, ...]:
    """Return fitted capacitor symbols with native evidence of touching the input."""
    dnp = {reference.casefold() for reference in observed.dnp_components}
    found: list[str] = []
    for reference, symbol in sorted(
        observed.component_symbols.items(), key=lambda item: item[0].casefold()
    ):
        if reference.casefold() in dnp or not is_capacitor_symbol(symbol):
            continue
        # Check native assignments even when the component inventory is incomplete.
        if any(
            pin.rpartition(".")[0] == reference.casefold()
            and input_net.casefold() in {net.casefold() for net in nets}
            for pin, nets in pins_by_net.items()
        ):
            found.append(reference)
    return tuple(found)
