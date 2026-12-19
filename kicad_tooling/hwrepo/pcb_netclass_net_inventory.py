"""Compare explicit net-class assignments with native schematic net names."""

from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .pcb_netclass_references import explicit_netclass_assignments


@dataclass(frozen=True, slots=True, order=True)
class NetclassUnobservedNet:
    net: str
    classes: tuple[str, ...]


def unobserved_netclass_nets(
    document: str, observed: NetlistContract
) -> tuple[NetclassUnobservedNet, ...]:
    """Find explicit assignment names absent from both native net inventories."""
    known = set(observed.nets) | set(observed.unconnected_nets)
    return tuple(
        NetclassUnobservedNet(net, classes)
        for net, classes in explicit_netclass_assignments(document)
        if net and classes and net.lstrip("/") not in known
    )
