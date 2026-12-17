"""Recognize bounded schematic evidence of split CAN termination."""

from .capacitor_symbols import is_capacitor_symbol
from .netlist_contract_models import NetlistContract
from .resistor_chain_paths import resistor_chain_paths
from .resistor_search_limits import MAX_RESISTOR_SEARCH_STEPS, ResistorSearchBudget


def has_split_can_termination(observed: NetlistContract, high: str, low: str) -> bool:
    """Recognize two fitted series legs totaling 108–132 ohms.

    Only exact native Device:R legs and an unshared midpoint, optionally
    connected to recognized fitted capacitors, qualify. This is a topology hint.
    """
    paths = resistor_chain_paths(
        observed, (high, low), 2, 132, budget=ResistorSearchBudget(MAX_RESISTOR_SEARCH_STEPS)
    )
    for path in paths:
        if len(path.references) != 2 or path.resistance is None or not 108 <= path.resistance <= 132:
            continue
        refs = {ref.casefold() for ref in path.references}
        midpoint = next(
            (
                pins
                for net, pins in observed.nets.items()
                if net not in {high, low}
                and refs <= {pin.rpartition(".")[0].casefold() for pin in pins}
            ),
            (),
        )
        if not midpoint:
            continue
        dnp = {ref.casefold() for ref in observed.dnp_components}
        if all(
            (ref := pin.rpartition(".")[0]).casefold() in refs
            or (
                ref.casefold() not in dnp
                and is_capacitor_symbol(observed.component_symbols.get(ref, ""))
            )
            for pin in midpoint
        ):
            return True
    return False
