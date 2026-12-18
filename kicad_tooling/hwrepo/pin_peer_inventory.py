"""Require complete native inventories for observed external net members."""

from collections.abc import Mapping

from .netlist_contract_models import NetlistContract
from .pin_complete_inventory import incomplete_symbol_pins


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
    return incomplete_symbol_pins(observed, peers)
