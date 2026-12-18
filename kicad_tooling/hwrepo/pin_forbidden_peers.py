"""Check reviewed pin isolation with explicit native identity coverage."""

from collections.abc import Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    connected_pin_net_index,
    contradictory_native_pins,
)


def forbidden_peer_issues(
    observed: NetlistContract, assignments: Mapping[str, str], forbidden: tuple[str, ...]
) -> tuple[str, ...]:
    """Report unknown or shorted forbidden pins, including known open pins."""
    if not forbidden:
        return ()
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    symbols = casefolded_unique_index(observed.component_symbols)
    components = casefolded_unique_index(observed.components)
    ambiguous = ambiguous_native_pin_spellings(observed) | contradictory_native_pins(observed)
    nets = connected_pin_net_index(observed)
    issues: list[str] = []
    for pin in forbidden:
        key = pin.casefold()
        ref, _, number = key.rpartition(".")
        inventory = inventories.get(ref)
        if (
            ref not in components
            or ref not in symbols
            or inventory is None
            or len({n.casefold() for n in inventory}) != len(inventory)
            or number not in {n.casefold() for n in inventory}
            or key in ambiguous
            or len(nets.get(key, ())) > 1
        ):
            issues.append(f"{pin} has unknown or ambiguous native identity")
        elif shared := set(nets.get(key, ())) & set(assignments.values()):
            issues.append(f"{pin} shares forbidden net {sorted(shared)}")
    return tuple(issues)
