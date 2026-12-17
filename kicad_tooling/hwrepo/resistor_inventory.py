"""Find fitted two-pin resistor branches even when their values are unknown."""

from __future__ import annotations

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index
from .resistor_paths import RESISTOR_REFERENCE_PATTERN, resistance_decimal_ohms


def unparsed_resistors_on_net(
    observed: NetlistContract, net: str, *, other_nets: frozenset[str] | None = None
) -> tuple[str, ...]:
    """Return recognized fitted two-pin resistors with unsupported values on a net."""
    pins_by_net = netlist_pin_net_index(observed)
    open_pins = native_open_pins(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    found: list[str] = []
    for reference, component in observed.components.items():
        symbol = lookup_unique_casefold(observed.component_symbols, reference)
        if (
            reference.casefold() in dnp
            or not (
                RESISTOR_REFERENCE_PATTERN.fullmatch(reference)
                or (symbol or "").casefold() == "device:r"
            )
            or resistance_decimal_ohms(component.value) is not None
        ):
            continue
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if inventory is None or len(inventory) != 2 or len({n.casefold() for n in inventory}) != 2:
            continue
        if any(f"{reference}.{number}".casefold() in open_pins for number in inventory):
            continue
        assignments = [
            pins_by_net.get(f"{reference}.{number}".casefold(), frozenset()) for number in inventory
        ]
        if any(len(nets) != 1 for nets in assignments):
            continue
        first, second = (next(iter(nets)).casefold() for nets in assignments)
        if (
            first != second
            and net.casefold() in (first, second)
            and (
                other_nets is None
                or {first, second} <= {item.casefold() for item in other_nets} | {net.casefold()}
            )
        ):
            found.append(reference)
    return tuple(sorted(found, key=str.casefold))
