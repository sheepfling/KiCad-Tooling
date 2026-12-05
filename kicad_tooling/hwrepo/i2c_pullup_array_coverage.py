"""Detect likely unmapped resistor-array bias evidence on I2C lines."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from .netlist_contract_models import NetlistContract
from .resistor_paths import (
    VISIBLE_PULLUP_MAX_OHMS,
    VISIBLE_PULLUP_MIN_OHMS,
    positive_power_nets,
    resistance_ohms,
)

_ARRAY_VALUE = re.compile(r"^\s*[0-9]+\s*[xX]\s*(?P<element>.+?)\s*$")


@dataclass(frozen=True, slots=True)
class I2cPullupArrayHint:
    """One completely inventoried array touching an I2C line and positive rail."""

    reference: str
    symbol: str
    value: str
    element_resistance_ohms: float
    signal_nets: tuple[str, ...]
    rail_nets: tuple[str, ...]
    pin_assignments: tuple[str, ...]


def i2c_pullup_array_hints(
    observed: NetlistContract,
    signal_nets: Iterable[str],
) -> tuple[I2cPullupArrayHint, ...]:
    """Find array-shaped components that may bias an I2C line to a positive rail.

    The native pin assignments and symbol/value metadata only establish a
    candidate. They do not reveal the array's internal channel topology.
    """
    requested_signal_order = tuple(dict.fromkeys(net.casefold() for net in signal_nets))
    requested_signals = set(requested_signal_order)
    if not requested_signals:
        return ()

    actual_nets = {net.casefold(): net for net in observed.nets}
    positive_nets = {net.casefold() for net in positive_power_nets(observed)}
    if not positive_nets:
        return ()

    assignments, ambiguous = _component_pin_assignments(observed)
    unconnected = _unconnected_pins(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    hints: list[I2cPullupArrayHint] = []
    for reference, component in observed.components.items():
        key = reference.casefold()
        symbol = observed.component_symbols.get(reference)
        inventory = observed.component_pin_numbers.get(reference)
        if (
            key in dnp
            or symbol is None
            or inventory is None
            or not _is_resistor_array_symbol(symbol)
            or len(inventory) < 3
            or len({number.casefold() for number in inventory}) != len(inventory)
        ):
            continue
        element_value = _array_element_resistance(component.value)
        if element_value is None or not (
            VISIBLE_PULLUP_MIN_OHMS <= element_value <= VISIBLE_PULLUP_MAX_OHMS
        ):
            continue

        expected_pins = {f"{reference}.{number}".casefold() for number in inventory}
        observed_pins = {
            pin
            for pin in (*assignments.keys(), *unconnected)
            if pin.rsplit(".", 1)[0].casefold() == key
        }
        if observed_pins != expected_pins or any(pin in ambiguous for pin in expected_pins):
            continue
        if any((pin in assignments) == (pin in unconnected) for pin in expected_pins):
            continue

        signal_pins = tuple(
            sorted(
                (
                    pin
                    for pin in expected_pins
                    if assignments.get(pin, "").casefold() in requested_signals
                ),
                key=lambda pin: (pin.casefold(), pin),
            )
        )
        rail_pins = tuple(
            sorted(
                (
                    pin
                    for pin in expected_pins
                    if assignments.get(pin, "").casefold() in positive_nets
                ),
                key=lambda pin: (pin.casefold(), pin),
            )
        )
        signal_net_keys = {assignments[pin].casefold() for pin in signal_pins}
        rail_net_keys = {assignments[pin].casefold() for pin in rail_pins}
        if not signal_pins or not rail_pins or signal_net_keys & rail_net_keys:
            continue

        pin_assignments = tuple(
            sorted(
                (
                    f"{reference}.{number}={assignments[f'{reference}.{number}'.casefold()]}"
                    if f"{reference}.{number}".casefold() in assignments
                    else f"{reference}.{number}=<no-connect>"
                    for number in inventory
                ),
                key=lambda item: (item.casefold(), item),
            )
        )
        hints.append(
            I2cPullupArrayHint(
                reference=reference,
                symbol=symbol,
                value=component.value,
                element_resistance_ohms=element_value,
                signal_nets=tuple(
                    actual_nets[net] for net in requested_signal_order if net in signal_net_keys
                ),
                rail_nets=tuple(actual_nets[net] for net in sorted(rail_net_keys)),
                pin_assignments=pin_assignments,
            )
        )
    return tuple(sorted(hints, key=lambda item: (item.reference.casefold(), item.reference)))


def _is_resistor_array_symbol(symbol: str) -> bool:
    leaf = symbol.rsplit(":", 1)[-1].casefold()
    return leaf.startswith(("r_array_", "resistorarray"))


def _array_element_resistance(value: str) -> float | None:
    match = _ARRAY_VALUE.fullmatch(value)
    if match is None:
        return None
    return resistance_ohms(match.group("element"))


def _component_pin_assignments(
    observed: NetlistContract,
) -> tuple[dict[str, str], frozenset[str]]:
    assignments: dict[str, str] = {}
    ambiguous: set[str] = set()
    for net, pins in observed.nets.items():
        seen_in_net: set[str] = set()
        for pin in pins:
            key = pin.casefold()
            if key in seen_in_net:
                ambiguous.add(key)
            seen_in_net.add(key)
            previous = assignments.get(key)
            if previous is not None and previous.casefold() != net.casefold():
                ambiguous.add(key)
            else:
                assignments[key] = net
    return assignments, frozenset(ambiguous)


def _unconnected_pins(observed: NetlistContract) -> frozenset[str]:
    return frozenset(pin.casefold() for pins in observed.unconnected_nets.values() for pin in pins)
