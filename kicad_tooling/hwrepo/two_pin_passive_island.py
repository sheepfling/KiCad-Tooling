"""Review passives spanning two singleton native nets."""

from .netlist_contract_models import NetlistContract
from .two_pin_passive_inventory import PassiveTerminalInventory, passive_terminal_inventory


def isolated_passive_net_pairs(observed: NetlistContract) -> tuple[PassiveTerminalInventory, ...]:
    """Find distinct assigned nets containing only the corresponding passive pin.

    Raw native membership is used so additional unverified or unfitted members
    prevent a singleton claim.
    """
    members = {net: tuple(pin.casefold() for pin in pins) for net, pins in observed.nets.items()}
    findings: list[PassiveTerminalInventory] = []
    for item in passive_terminal_inventory(observed):
        first, second = item.nets
        if first is None or second is None or first == second:
            continue
        if members.get(first) != (item.pins[0].casefold(),):
            continue
        if members.get(second) != (item.pins[1].casefold(),):
            continue
        findings.append(item)
    return tuple(findings)
