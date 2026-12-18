"""Conservative review hints for power inputs without a recognized source path."""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Mapping
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_identity import connector_candidate_references, power_function_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    AssignedPinNumbersByReference,
    ambiguous_native_pin_spellings,
    assigned_pin_numbers_by_reference,
    native_open_pins,
    native_two_pin_nets,
    netlist_pin_inventory_contains,
    netlist_pin_net_assignments,
)
from .power_output_inventory import fitted_power_outputs_by_net
from .resistor_paths import (
    resistance_ohms,
)
from .return_nets import is_return_like_net_name

_RESISTOR_SYMBOL = re.compile(r"^Device:R(?:_[A-Za-z0-9_]+)?$", re.IGNORECASE)
_INDUCTOR_SYMBOL = re.compile(r"^Device:L(?:_[A-Za-z0-9_]+)?$", re.IGNORECASE)
_SUPPORTED_FIXED_PATH_SYMBOLS = frozenset(
    {
        "device:ferritebead",
        "device:fuse",
        "device:polyfuse",
    }
)
_BRIDGED_JUMPER_TOPOLOGIES: Mapping[str, tuple[Mapping[str, str], tuple[tuple[str, ...], ...]]] = (
    MappingProxyType(
        {
            "jumper:solderjumper_2_bridged": (
                MappingProxyType({"1": "a", "2": "b"}),
                (("1", "2"),),
            ),
            "jumper:solderjumper_3_bridged12": (
                MappingProxyType({"1": "a", "2": "c", "3": "b"}),
                (("1", "2"),),
            ),
            "jumper:solderjumper_3_bridged123": (
                MappingProxyType({"1": "a", "2": "c", "3": "b"}),
                (("1", "2", "3"),),
            ),
        }
    )
)
_SUPPORTED_DIRECTIONAL_PATH_SYMBOLS = frozenset({"device:d", "device:d_schottky"})


@dataclass(frozen=True, slots=True)
class PowerInputSourcePathGap:
    """A power input lacking a recognized source anchor or bounded path."""

    net: str
    input_pins: tuple[str, ...]
    capacitor_references: tuple[str, ...]
    source_nets: tuple[str, ...]
    review_basis: Literal["decoupled_input", "exact_vref_supply_label"]


def power_path_return_net_names(
    observed: NetlistContract, open_pins: frozenset[str]
) -> frozenset[str]:
    dnp = {reference.casefold() for reference in observed.dnp_components}
    unreliable = (
        open_pins
        | ambiguous_native_pin_spellings(observed)
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if kind.casefold() == "no_connect"
        }
    )
    components = {reference.casefold() for reference in observed.components}
    assignments = netlist_pin_net_assignments(observed)
    return frozenset(
        net
        for net, pins in observed.nets.items()
        if is_return_like_net_name(net)
        or any(
            is_return_like_net_name(observed.pin_functions.get(pin, ""))
            and pin.casefold() not in unreliable
            and pin.rpartition(".")[0].casefold() not in dnp
            and pin.rpartition(".")[0].casefold() in components
            and netlist_pin_inventory_contains(observed, pin) is True
            and assignments.get(pin.casefold(), ()) == (net,)
            for pin in pins
        )
    )


def _fitted_capacitors_to_return(
    observed: NetlistContract,
    nets_by_pin: Mapping[str, AbstractSet[str]],
    assigned_numbers: AssignedPinNumbersByReference,
    return_nets: frozenset[str],
) -> dict[str, set[str]]:
    dnp = {reference.casefold() for reference in observed.dnp_components}
    capacitors_by_supply_net: dict[str, set[str]] = {}
    for reference, symbol in observed.component_symbols.items():
        if reference.casefold() in dnp or not is_capacitor_symbol(symbol):
            continue
        if lookup_unique_casefold(observed.components, reference) is None:
            continue
        endpoints = native_two_pin_nets(observed, reference, nets_by_pin, assigned_numbers)
        if endpoints is None:
            continue
        endpoint_returns = set(endpoints) & return_nets
        if len(endpoint_returns) != 1:
            continue
        supply_net = next(iter(set(endpoints) - endpoint_returns))
        capacitors_by_supply_net.setdefault(supply_net, set()).add(reference)
    return capacitors_by_supply_net


def _supported_path_edges(
    observed: NetlistContract,
    nets_by_pin: Mapping[str, AbstractSet[str]],
    assigned_numbers: AssignedPinNumbersByReference,
) -> dict[str, set[str]]:
    dnp = {reference.casefold() for reference in observed.dnp_components}
    adjacent: dict[str, set[str]] = {}
    for reference, symbol in observed.component_symbols.items():
        if reference.casefold() in dnp:
            continue
        component = lookup_unique_casefold(observed.components, reference)
        if component is None:
            continue
        symbol_key = symbol.casefold()
        jumper_topology = _BRIDGED_JUMPER_TOPOLOGIES.get(symbol_key)
        if jumper_topology is not None:
            expected_roles, bridged_pin_groups = jumper_topology
            pin_numbers: tuple[str, ...] | None = lookup_unique_casefold(
                observed.component_pin_numbers, reference
            )
            if (
                not isinstance(pin_numbers, tuple)
                or len(pin_numbers) != len(expected_roles)
                or {number.casefold() for number in pin_numbers} != set(expected_roles)
                or assigned_numbers.get(reference.casefold(), frozenset()) != set(expected_roles)
            ):
                continue
            nets_by_pin_number: dict[str, str] = {}
            for number in pin_numbers:
                pin = f"{reference}.{number}"
                function: str | None = lookup_unique_casefold(observed.pin_functions, pin)
                function_key = function.strip().casefold() if isinstance(function, str) else ""
                number_key = number.casefold()
                if expected_roles.get(number_key) != function_key:
                    break
                assigned = nets_by_pin.get(pin.casefold(), set())
                if len(assigned) != 1:
                    break
                nets_by_pin_number[number_key] = next(iter(assigned))
            else:
                for group in bridged_pin_groups:
                    group_nets = tuple(nets_by_pin_number[number] for number in group)
                    for index, first in enumerate(group_nets):
                        for second in group_nets[index + 1 :]:
                            if first == second:
                                continue
                            adjacent.setdefault(first, set()).add(second)
                            adjacent.setdefault(second, set()).add(first)
            continue
        if symbol_key in _SUPPORTED_DIRECTIONAL_PATH_SYMBOLS:
            pin_numbers: tuple[str, ...] | None = lookup_unique_casefold(
                observed.component_pin_numbers, reference
            )
            if (
                not isinstance(pin_numbers, tuple)
                or len(pin_numbers) != 2
                or len({number.casefold() for number in pin_numbers}) != 2
                or assigned_numbers.get(reference.casefold(), frozenset())
                != {number.casefold() for number in pin_numbers}
            ):
                continue
            nets_by_role: dict[str, set[str]] = {"a": set(), "k": set()}
            for number in pin_numbers:
                pin = f"{reference}.{number}"
                function: str | None = lookup_unique_casefold(observed.pin_functions, pin)
                function_key = function.strip().casefold() if isinstance(function, str) else ""
                if function_key not in nets_by_role:
                    break
                assigned = nets_by_pin.get(pin.casefold(), set())
                if len(assigned) != 1:
                    break
                nets_by_role[function_key].update(assigned)
            else:
                anode_nets = nets_by_role["a"]
                cathode_nets = nets_by_role["k"]
                if len(anode_nets) == 1 and len(cathode_nets) == 1 and anode_nets != cathode_nets:
                    # Search starts at the load and walks upstream toward a source.
                    # A conducting diode therefore permits cathode -> anode only.
                    cathode_net = next(iter(cathode_nets))
                    anode_net = next(iter(anode_nets))
                    adjacent.setdefault(cathode_net, set()).add(anode_net)
            continue
        if _RESISTOR_SYMBOL.fullmatch(symbol):
            resistance = resistance_ohms(component.value)
            if resistance is None or resistance > 1.0:
                continue
        elif not (
            _INDUCTOR_SYMBOL.fullmatch(symbol) or symbol.casefold() in _SUPPORTED_FIXED_PATH_SYMBOLS
        ):
            continue
        endpoints = native_two_pin_nets(observed, reference, nets_by_pin, assigned_numbers)
        if endpoints is None:
            continue
        first, second = endpoints
        adjacent.setdefault(first, set()).add(second)
        adjacent.setdefault(second, set()).add(first)
    return adjacent


def _reaches_any_source(
    start: str,
    source_nets: AbstractSet[str],
    adjacent: Mapping[str, AbstractSet[str]],
) -> bool:
    pending = deque((start,))
    visited = {start}
    while pending:
        net = pending.popleft()
        if net in source_nets:
            return True
        for candidate in sorted(adjacent.get(net, ())):
            if candidate not in visited:
                visited.add(candidate)
                pending.append(candidate)
    return False


def power_inputs_without_supported_source_paths(
    observed: NetlistContract,
    *,
    covered_input_pins: frozenset[str] = frozenset(),
    declared_connector_references: tuple[str, ...] = (),
) -> tuple[PowerInputSourcePathGap, ...]:
    """Find bounded source-path review candidates from native netlist evidence.

    A candidate must be a fitted internal ``power_in`` pin on a net with a
    fitted two-terminal capacitor to a recognized return, or on the exact
    case-insensitive net label ``VREF``. It is reported when no recognized
    positive-rail or fitted ``power_out`` source anchor exists, or when an
    anchor exists but no bounded path reaches it. Paths count only
    through fitted, exactly inventoried two-pin resistors at or below 1 ohm,
    inductors, ferrite beads, fuses, polyfuses, or exact bridged solder-jumper
    identities with their native pin roles. Three-terminal jumpers are limited
    to the exact ``Bridged12`` and ``Bridged123`` variants. Exact
    ``Device:D`` and ``Device:D_Schottky`` symbols count only when native pin
    functions uniquely identify anode and cathode; the search follows the
    conducting direction. This is a review heuristic, not a proof that a
    particular path is required.
    """
    dnp = {reference.casefold() for reference in observed.dnp_components}
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    open_pins = native_open_pins(observed)
    unreliable = (
        open_pins
        | ambiguous_native_pin_spellings(observed)
        | {
            pin.casefold()
            for pin, kind in observed.pin_electrical_types.items()
            if kind.casefold() == "no_connect"
        }
    )
    nets_by_pin = {
        pin: set(nets)
        for pin, nets in netlist_pin_net_assignments(observed).items()
        if pin not in unreliable and len(nets) == 1
    }

    return_nets = power_path_return_net_names(observed, open_pins)
    fitted_outputs = fitted_power_outputs_by_net(observed)
    source_nets = {
        net
        for net in observed.nets
        if net not in return_nets and (power_function_key(net) is not None or net in fitted_outputs)
    }
    assigned_numbers = assigned_pin_numbers_by_reference(nets_by_pin)
    capacitors_by_supply_net = _fitted_capacitors_to_return(
        observed, nets_by_pin, assigned_numbers, return_nets
    )
    adjacent = _supported_path_edges(observed, nets_by_pin, assigned_numbers)
    covered = {pin.casefold() for pin in covered_input_pins}
    pins_by_net: dict[str, set[str]] = {}
    for pin, electrical_type in observed.pin_electrical_types.items():
        if (
            electrical_type.casefold() != "power_in"
            or pin.casefold() in covered
            or pin.casefold() in unreliable
            or netlist_pin_inventory_contains(observed, pin) is not True
        ):
            continue
        reference = pin.rsplit(".", 1)[0]
        if (
            reference.casefold() in dnp
            or reference.casefold() in connector_references
            or lookup_unique_casefold(observed.components, reference) is None
        ):
            continue
        assigned_nets = nets_by_pin.get(pin.casefold(), set())
        if len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        if net in return_nets:
            continue
        if net not in capacitors_by_supply_net and net.casefold() != "vref":
            continue
        if net in source_nets or _reaches_any_source(net, source_nets, adjacent):
            continue
        pins_by_net.setdefault(net, set()).add(pin)

    return tuple(
        PowerInputSourcePathGap(
            net=net,
            input_pins=tuple(sorted(pins)),
            capacitor_references=tuple(sorted(capacitors_by_supply_net.get(net, ()))),
            source_nets=tuple(sorted(source_nets)),
            review_basis=(
                "decoupled_input" if net in capacitors_by_supply_net else "exact_vref_supply_label"
            ),
        )
        for net, pins in sorted(pins_by_net.items())
    )
