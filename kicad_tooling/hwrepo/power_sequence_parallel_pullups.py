"""Identify direct native resistor branches on a reviewed power-good net."""

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_two_pin_nets,
    netlist_pin_net_index,
)


def other_power_good_resistor_branches(
    observed: NetlistContract, reference: str, signal: str
) -> tuple[tuple[str, str], ...]:
    """Return other fitted Device:R parts and their opposite net, regardless of value."""
    symbols = casefolded_unique_index(observed.component_symbols)
    dnp = {item.casefold() for item in observed.dnp_components}
    connected = connected_pin_net_index(observed)
    assigned = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    matches: list[tuple[str, str]] = []
    for candidate in observed.components:
        key = candidate.casefold()
        if (
            key == reference.casefold()
            or key in dnp
            or symbols.get(key, "").casefold() != "device:r"
        ):
            continue
        nets = native_two_pin_nets(observed, candidate, connected, assigned)
        if nets is not None and signal in nets:
            matches.append((candidate, nets[1] if nets[0] == signal else nets[0]))
    return tuple(sorted(matches, key=lambda item: item[0].casefold()))
