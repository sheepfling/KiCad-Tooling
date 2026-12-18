"""Require complete native inventories for observed external net members."""

from collections.abc import Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .pin_complete_inventory import incomplete_symbol_references


def incomplete_peer_pins(
    observed: NetlistContract, assignments: Mapping[str, str], rule_pins: tuple[str, ...]
) -> tuple[str, ...]:
    """Return external fitted net nodes lacking complete symbol inventory evidence."""
    own = {pin.rpartition(".")[0].casefold() for pin in rule_pins}
    dnp = {ref.casefold() for ref in observed.dnp_components}
    symbols = {ref.casefold(): symbol for ref, symbol in observed.component_symbols.items()}
    nets = set(assignments.values())
    peers = tuple(
        pin
        for net, pins in observed.nets.items()
        if net in nets
        for pin in pins
        if (ref := pin.rpartition(".")[0].casefold()) not in own | dnp
        and not symbols.get(ref, "").casefold().startswith("power:")
    )
    incomplete = {ref.casefold() for ref in incomplete_symbol_references(observed, peers)}
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    return tuple(
        sorted(
            pin
            for pin in peers
            if (ref := pin.rpartition(".")[0].casefold()) in incomplete
            or pin.rpartition(".")[2].casefold()
            not in {number.casefold() for number in inventories.get(ref, ())}
        )
    )
