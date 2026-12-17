"""Inventory bounded two-leg resistor paths with isolated or capacitor-loaded midpoints."""

from .capacitor_symbols import is_capacitor_symbol
from .netlist_contract_models import NetlistContract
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
    found: list[ResistorChainPath] = []
    for path in paths:
        if len(path.references) != 2:
            continue
        refs = {ref.casefold() for ref in path.references}
        midpoint = next(
            (
                pins
                for net, pins in observed.nets.items()
                if net not in {first, second}
                and refs <= {pin.rpartition(".")[0].casefold() for pin in pins}
            ),
            (),
        )
        if midpoint and all(
            (ref := pin.rpartition(".")[0]).casefold() in refs
            or (
                ref.casefold() not in dnp
                and is_capacitor_symbol(observed.component_symbols.get(ref, ""))
            )
            for pin in midpoint
        ):
            found.append(path)
    return tuple(found)
