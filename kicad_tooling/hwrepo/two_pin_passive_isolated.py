"""Review fitted passives with both native terminals unassigned or open."""

from .netlist_contract_models import NetlistContract
from .two_pin_passive_inventory import PassiveTerminalInventory, passive_terminal_inventory


def isolated_two_pin_passives(observed: NetlistContract) -> tuple[PassiveTerminalInventory, ...]:
    """Return complete supported passives with no connected terminal."""
    return tuple(item for item in passive_terminal_inventory(observed) if item.nets == (None, None))
