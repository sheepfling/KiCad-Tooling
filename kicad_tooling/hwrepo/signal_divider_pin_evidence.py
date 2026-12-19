"""Reliable native pin evidence for mapped signal dividers."""

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_inventory_contains


def divider_pin_evidence(
    pins: tuple[str, ...],
    observed: NetlistContract,
    pins_by_net: Mapping[str, AbstractSet[str]],
) -> tuple[dict[str, tuple[str, ...]], tuple[str, ...]]:
    """Collect exact net evidence and reject ambiguous mapped assignments."""
    open_pins = native_open_pins(observed)
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    nets: dict[str, tuple[str, ...]] = {}
    issues: list[str] = []
    for pin in pins:
        if pin.casefold() in open_pins:
            issues.append(f"{pin} is explicitly unconnected in native evidence")
        inventory = netlist_pin_inventory_contains(observed, pin)
        if inventory is None:
            issues.append(f"{pin} has no native component-pin inventory")
        elif not inventory:
            issues.append(f"{pin} is absent from the native component-pin inventory")
        if pin.casefold() not in reliable and pin.casefold() not in open_pins:
            issues.append(f"{pin} native assignment is ambiguous or unverified")
        nets[pin] = tuple(sorted(pins_by_net.get(pin.casefold(), ())))
    return nets, tuple(issues)
