"""Find fitted native resistors that invalidate a single pull-up model."""

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_two_pin_nets,
    netlist_pin_net_index,
)


def parallel_power_good_resistors(
    observed: NetlistContract, reference: str, signal: str, supply: str
) -> tuple[str, ...]:
    """Identify direct parallel Device:R parts independently of their value."""
    symbols = casefolded_unique_index(observed.component_symbols)
    dnp = {item.casefold() for item in observed.dnp_components}
    connected = connected_pin_net_index(observed)
    assigned = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    matches: list[str] = []
    for candidate in observed.components:
        key = candidate.casefold()
        if (
            key == reference.casefold()
            or key in dnp
            or symbols.get(key, "").casefold() != "device:r"
        ):
            continue
        nets = native_two_pin_nets(observed, candidate, connected, assigned)
        if nets is not None and set(nets) == {signal, supply}:
            matches.append(candidate)
    return tuple(sorted(matches, key=str.casefold))
