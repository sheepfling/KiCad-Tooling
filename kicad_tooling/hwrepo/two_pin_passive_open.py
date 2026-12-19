"""Review fitted two-terminal passives with one unassigned native pin."""

from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .two_pin_passive_inventory import passive_terminal_inventory


@dataclass(frozen=True, slots=True)
class OpenPassive:
    reference: str
    symbol: str
    value: str
    connected_pin: str
    connected_net: str
    open_pin: str
    open_state: str


def open_two_pin_passives(observed: NetlistContract) -> tuple[OpenPassive, ...]:
    """Review one-open passives with complete, unique native pin evidence.

    An absent assignment is distinguished from a native explicit open.
    A deliberately open terminal remains a valid possibility.
    """
    findings: list[OpenPassive] = []
    for item in passive_terminal_inventory(observed):
        if sum(net is not None for net in item.nets) != 1:
            continue
        connected = 0 if item.nets[0] is not None else 1
        opened = 1 - connected
        net = item.nets[connected]
        assert net is not None
        findings.append(
            OpenPassive(
                item.reference,
                item.symbol,
                item.value,
                item.pins[connected],
                net,
                item.pins[opened],
                item.states[opened],
            )
        )
    return tuple(findings)
