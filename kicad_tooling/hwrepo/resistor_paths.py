"""Resistor paths for deterministic KiCad bus analysis."""

from __future__ import annotations

import re
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from decimal import Decimal, DecimalException, localcontext
from types import MappingProxyType
from typing import TypeAlias

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import power_function_key
from .decimal_calculation import calculation_context
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import ComponentContract, NetlistContract
from .netlist_pin_assignments import (
    AssignedPinNumbersByReference,
    NetlistPinNetIndex,
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_open_pins,
    native_two_pin_nets,
    netlist_pin_net_index,
)

RESISTOR_REFERENCE_PATTERN = re.compile(r"^R[A-Z]*[0-9]+$", re.IGNORECASE)
VISIBLE_PULLUP_MIN_OHMS = 1_000.0
VISIBLE_PULLUP_MAX_OHMS = 100_000.0

_ENGINEERING_VALUE = re.compile(r"^(?P<whole>[0-9]+)(?P<unit>[kKrRmM])(?P<fraction>[0-9]+)$")

_STANDARD_VALUE = re.compile(r"^(?P<amount>[0-9]+(?:\.[0-9]+)?)(?P<unit>[kKrRmM]?)$")


@dataclass(frozen=True, slots=True)
class VisibleResistorPath:
    references: tuple[str, ...]
    resistance_ohms: float
    rail_net: str


VisibleResistorPathsByNet: TypeAlias = Mapping[str, tuple[VisibleResistorPath, ...]]


# Compatibility name retained for existing bus-analysis callers.
VisiblePullupPath = VisibleResistorPath


@dataclass(frozen=True, slots=True)
class DirectResistor:
    reference: str
    resistance_ohms: float
    first_net: str
    second_net: str


def resistance_decimal_ohms(value: str) -> Decimal | None:
    """Parse supported resistance spellings without rounding to binary floats."""
    if len(value) > 128:
        return None
    compact = re.sub(r"(?:Ω|Ω|ohms?)$", "", value.strip(), flags=re.IGNORECASE).replace(" ", "")
    engineering = _ENGINEERING_VALUE.fullmatch(compact)
    if engineering is not None:
        amount = Decimal(f"{engineering['whole']}.{engineering['fraction']}")
        unit = engineering["unit"]
    else:
        standard = _STANDARD_VALUE.fullmatch(compact)
        if standard is None:
            return None
        amount = Decimal(standard["amount"])
        unit = standard["unit"]
    try:
        with localcontext(calculation_context(140)):
            return (
                amount
                * {
                    "": 1,
                    "r": 1,
                    "R": 1,
                    "k": 1000,
                    "K": 1000,
                    "m": Decimal("0.001"),
                    "M": 1000000,
                }[unit]
            )
    except DecimalException:
        return None


def resistance_ohms(value: str) -> float | None:
    """Return the legacy float representation for value-based path heuristics."""
    amount = resistance_decimal_ohms(value)
    return None if amount is None else float(amount)


def direct_resistors(
    observed: NetlistContract,
    *,
    include_zero_ohm: bool = False,
    include_device_r_symbol: bool = False,
    require_device_r_symbol: bool = False,
) -> tuple[DirectResistor, ...]:
    """Return fitted two-terminal resistors with two unique net assignments.

    Zero-ohm bridges are excluded for path/value heuristics by default. A
    topology completeness check can include them because they can bypass a
    mapped series element. Callers may opt into the exact native ``Device:R``
    identity for non-R references; that path requires complete pins 1 and 2
    with one unique net assignment per pin. Strict callers may require the
    native Device:R symbol even for resistor-shaped references.
    """
    pin_nets: dict[str, set[str]] = {}
    open_pins = native_open_pins(observed)
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin, set()).add(net)
    component_pins: dict[str, set[str]] = {}
    for pin in set(observed.pin_functions) | set(pin_nets):
        component_pins.setdefault(pin.rsplit(".", 1)[0], set()).add(pin)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    symbols: Mapping[str, str] = (
        casefolded_unique_index(observed.component_symbols) if require_device_r_symbol else {}
    )
    components: Mapping[str, ComponentContract] = (
        casefolded_unique_index(observed.components) if require_device_r_symbol else {}
    )
    reliable = reliable_native_pin_assignments(observed) if require_device_r_symbol else {}
    connected: NetlistPinNetIndex = (
        connected_pin_net_index(observed) if require_device_r_symbol else {}
    )
    assigned: AssignedPinNumbersByReference = (
        assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
        if require_device_r_symbol
        else {}
    )
    resistors: list[DirectResistor] = []
    for reference, component in observed.components.items():
        if require_device_r_symbol and (
            reference.casefold() not in components
            or symbols.get(reference.casefold(), "").casefold() != "device:r"
            or native_two_pin_nets(observed, reference, connected, assigned, reliable=reliable)
            is None
        ):
            continue
        symbol_identified = (
            RESISTOR_REFERENCE_PATTERN.fullmatch(reference) is None
            and include_device_r_symbol
            and (observed.component_symbols.get(reference) or "").casefold() == "device:r"
        )
        if reference.casefold() in dnp or (
            RESISTOR_REFERENCE_PATTERN.fullmatch(reference) is None and not symbol_identified
        ):
            continue
        resistance = resistance_ohms(component.value)
        if resistance is None or resistance < 0 or (resistance == 0 and not include_zero_ohm):
            continue
        pins = component_pins.get(reference, set())
        known_pin_numbers = observed.component_pin_numbers.get(reference)
        if len(pins) != 2 or (known_pin_numbers is not None and len(known_pin_numbers) != 2):
            continue
        if any(pin.casefold() in open_pins for pin in pins):
            continue
        if symbol_identified and (
            known_pin_numbers is None
            or len(known_pin_numbers) != 2
            or set(known_pin_numbers) != {"1", "2"}
            or {pin.rsplit(".", 1)[-1] for pin in pins} != {"1", "2"}
        ):
            continue
        terminals = [pin_nets.get(pin, set()) for pin in pins]
        if any(len(nets) != 1 for nets in terminals):
            continue
        first_net, second_net = sorted(next(iter(nets)) for nets in terminals)
        if first_net == second_net:
            continue
        resistors.append(
            DirectResistor(
                reference=reference,
                resistance_ohms=resistance,
                first_net=first_net,
                second_net=second_net,
            )
        )
    return tuple(
        sorted(resistors, key=lambda item: (item.first_net, item.second_net, item.reference))
    )


def positive_power_nets(observed: NetlistContract) -> set[str]:
    """Return only the positive rails identified by a bounded native name/function map."""
    open_pins = native_open_pins(observed)
    positive_rails = {
        net
        for net, pins in observed.nets.items()
        if _positive_power_net_name_key(net) is not None
        or any(
            pin.casefold() not in open_pins
            and power_function_key(observed.pin_functions.get(pin, ""))
            for pin in pins
        )
    }
    return positive_rails


def positive_power_net_families(observed: NetlistContract) -> dict[str, str]:
    """Return recognized positive nets with one stable, narrow naming family."""
    open_pins = native_open_pins(observed)
    families: dict[str, str] = {}
    for net, pins in observed.nets.items():
        family = _positive_power_net_name_key(net)
        if family is None:
            pin_families = {
                key
                for pin in pins
                if pin.casefold() not in open_pins
                and (key := power_function_key(observed.pin_functions.get(pin, ""))) is not None
            }
            if len(pin_families) == 1:
                family = next(iter(pin_families))
        if family is not None:
            families[net] = family
    return families


def _positive_power_net_name_key(name: str) -> str | None:
    """Classify a complete net label without treating rail-like substrings as rails."""
    if name.strip().casefold() == "vmot":
        return "vmot"
    return power_function_key(name)


def visible_resistor_pullups(
    observed: NetlistContract, *, include_device_r_symbol: bool = False
) -> VisibleResistorPathsByNet:
    """Find direct or unbranched fitted resistor chains from a signal net to a named rail."""
    return visible_resistor_paths(
        observed,
        positive_power_nets(observed),
        minimum_resistor_ohms=VISIBLE_PULLUP_MIN_OHMS,
        maximum_resistor_ohms=VISIBLE_PULLUP_MAX_OHMS,
        minimum_path_ohms=VISIBLE_PULLUP_MIN_OHMS,
        maximum_path_ohms=VISIBLE_PULLUP_MAX_OHMS,
        include_device_r_symbol=include_device_r_symbol,
    )


def visible_resistor_paths(
    observed: NetlistContract,
    target_nets: AbstractSet[str],
    *,
    minimum_resistor_ohms: float | None = None,
    maximum_resistor_ohms: float | None = None,
    minimum_path_ohms: float | None = None,
    maximum_path_ohms: float | None = None,
    include_device_r_symbol: bool = False,
) -> VisibleResistorPathsByNet:
    """Find direct or unbranched fitted resistor chains to explicit target nets.

    Optional bounds preserve the I2C pull-up heuristic's conservative resistor
    window. Other review heuristics can ask only whether a conventional fitted
    resistor path is visible without assigning an electrical value requirement.
    Non-R references are included only when the caller opts into the exact
    native ``Device:R`` identity and complete two-pin evidence.
    """
    targets = {net.casefold(): net for net in target_nets}
    actual_net_names = {net.casefold(): net for net in observed.nets}
    resistors = {
        item.reference: item
        for item in direct_resistors(observed, include_device_r_symbol=include_device_r_symbol)
        if (minimum_resistor_ohms is None or item.resistance_ohms >= minimum_resistor_ohms)
        and (maximum_resistor_ohms is None or item.resistance_ohms <= maximum_resistor_ohms)
    }
    by_net: dict[str, list[DirectResistor]] = {}
    for resistor in resistors.values():
        by_net.setdefault(resistor.first_net.casefold(), []).append(resistor)
        by_net.setdefault(resistor.second_net.casefold(), []).append(resistor)

    paths: dict[str, dict[tuple[tuple[str, ...], str], VisibleResistorPath]] = {}

    def within_path_bounds(resistance_ohms: float) -> bool:
        return (minimum_path_ohms is None or resistance_ohms >= minimum_path_ohms) and (
            maximum_path_ohms is None or resistance_ohms <= maximum_path_ohms
        )

    def visit(
        start_net: str,
        current_net: str,
        references: tuple[str, ...],
        resistance_ohms: float,
        visited: frozenset[str],
    ) -> None:
        for resistor in by_net.get(current_net, ()):
            if resistor.reference in visited:
                continue
            next_net = (
                resistor.second_net.casefold()
                if resistor.first_net.casefold() == current_net
                else resistor.first_net.casefold()
            )
            path_references = (*references, resistor.reference)
            path_resistance = resistance_ohms + resistor.resistance_ohms
            if next_net in targets:
                if within_path_bounds(path_resistance):
                    path = VisibleResistorPath(
                        references=path_references,
                        resistance_ohms=path_resistance,
                        rail_net=targets[next_net],
                    )
                    actual_start_net = actual_net_names.get(start_net, start_net)
                    paths.setdefault(actual_start_net, {})[(path_references, next_net)] = path
                continue
            if next_net == start_net:
                continue

            # Only traverse a series junction with exactly two assigned pins,
            # both belonging to recognized fitted two-terminal resistors.
            actual_net = actual_net_names.get(next_net, next_net)
            junction_pins = tuple(observed.nets.get(actual_net, ()))
            if len(junction_pins) != 2 or len(set(junction_pins)) != 2:
                continue
            junction_references = {pin.rsplit(".", 1)[0] for pin in junction_pins}
            if len(junction_references) != 2 or resistor.reference not in junction_references:
                continue
            next_references = junction_references - {resistor.reference}
            if len(next_references) != 1:
                continue
            next_reference = next(iter(next_references))
            next_resistor = resistors.get(next_reference)
            if next_resistor is None or next_net not in {
                next_resistor.first_net.casefold(),
                next_resistor.second_net.casefold(),
            }:
                continue
            visit(
                start_net,
                next_net,
                path_references,
                path_resistance,
                visited | {resistor.reference},
            )

    for start_net in sorted(by_net):
        if start_net in targets:
            continue
        visit(start_net, start_net, (), 0.0, frozenset())

    return MappingProxyType(
        {
            net: tuple(
                sorted(
                    net_paths.values(),
                    key=lambda item: (
                        item.rail_net.casefold(),
                        item.references,
                        item.resistance_ohms,
                    ),
                )
            )
            for net, net_paths in sorted(paths.items())
        }
    )
