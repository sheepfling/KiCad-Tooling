"""Inventory bounded two-leg resistor paths with isolated or capacitor-loaded midpoints."""

from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import casefolded_unique_index
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_two_pin_nets,
    netlist_pin_net_index,
)
from .resistor_chain_paths import ResistorChainPath, resistor_chain_paths
from .resistor_search_limits import MAX_RESISTOR_SEARCH_STEPS, ResistorSearchBudget


def split_resistor_termination_paths(
    observed: NetlistContract, first: str, second: str
) -> tuple[ResistorChainPath, ...]:
    """Find fitted two-leg paths with an unshared or capacitor-loaded midpoint.

    The path inventory has no implicit resistance requirement. Callers select
    their own limits or compare against an independently authored map.
    """
    paths = resistor_chain_paths(
        observed, (first, second), 2, None, budget=ResistorSearchBudget(MAX_RESISTOR_SEARCH_STEPS)
    )
    dnp = {ref.casefold() for ref in observed.dnp_components}
    symbols = casefolded_unique_index(observed.component_symbols)
    components = casefolded_unique_index(observed.components)
    reliable = reliable_native_pin_assignments(observed)
    connected = connected_pin_net_index(observed)
    assigned = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    capacitor_nets: dict[str, tuple[str, str]] = {}
    for reference in components:
        if reference in dnp or not is_capacitor_symbol(symbols.get(reference, "")):
            continue
        endpoints = native_two_pin_nets(observed, reference, connected, assigned, reliable=reliable)
        if endpoints is not None:
            capacitor_nets[reference] = endpoints
    found: list[ResistorChainPath] = []
    for path in paths:
        if len(path.references) != 2:
            continue
        refs = {ref.casefold() for ref in path.references}
        midpoint = next(
            (
                (net, pins)
                for net, pins in observed.nets.items()
                if net not in {first, second}
                and refs <= {pin.rpartition(".")[0].casefold() for pin in pins}
            ),
            None,
        )
        if midpoint is None:
            continue
        net, pins = midpoint
        if pins and all(
            (ref := pin.rpartition(".")[0]).casefold() in refs
            or (ref.casefold() in capacitor_nets and net in capacitor_nets[ref.casefold()])
            for pin in pins
        ):
            found.append(path)
    return tuple(found)
