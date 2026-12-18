"""Recognize bounded USB connector and PHY endpoint pin groups."""

from __future__ import annotations

import re
from collections.abc import Iterable

from .bus_signal_pairs import usb_data_function_identity, usb_superspeed_function_identity
from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins
from .peer_reference_assignments import peer_reference_assignments
from .usb_peer_reference_types import (
    UsbEndpoint,
    UsbPeerPinNetIndex,
    UsbPeerSignalFamily,
    UsbReferencePinAssignment,
)

IC_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)


def pin_net_index(observed: NetlistContract) -> UsbPeerPinNetIndex:
    open_pins = native_open_pins(observed)
    by_pin: dict[str, set[str]] = {}
    by_net: dict[str, set[str]] = {}
    by_net_name: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        net_key = net.casefold()
        for pin in pins:
            pin_key = pin.casefold()
            if pin_key not in open_pins:
                by_pin.setdefault(pin_key, set()).add(net)
            by_net.setdefault(net_key, set()).add(pin_key)
            by_net_name.setdefault(net, set()).add(pin_key)
    return UsbPeerPinNetIndex(
        nets_by_pin_key={pin: frozenset(nets) for pin, nets in by_pin.items()},
        pin_keys_by_net_key={net: frozenset(pins) for net, pins in by_net.items()},
        pin_keys_by_net_name={net: frozenset(pins) for net, pins in by_net_name.items()},
    )


def usb_endpoint_reference_pins(
    observed: NetlistContract,
    reference: str,
    *,
    exact_net_identity: bool = False,
) -> tuple[UsbReferencePinAssignment, ...] | None:
    """Return complete, uniquely assigned explicit signal-reference pins for one endpoint."""
    assignments = pin_net_index(observed)
    pin_inventories = casefolded_unique_index(observed.component_pin_numbers)
    numbers = pin_inventories.get(reference.casefold())
    if not numbers or len({number.casefold() for number in numbers}) != len(numbers):
        return None
    evidence = peer_reference_assignments(
        reference,
        observed,
        assignments.nets_by_pin_key,
        numbers,
        exact_net_identity=exact_net_identity,
    )
    if evidence.net is None:
        return None
    return tuple(
        UsbReferencePinAssignment(
            pin=item.pin,
            function=item.function,
            electrical_type=item.electrical_type,
            net=item.net,
        )
        for item in evidence.pins
    )


def usb_endpoint(
    reference: str,
    observed: NetlistContract,
    *,
    connector: bool,
    assignments: UsbPeerPinNetIndex,
    exact_net_identity: bool = False,
) -> tuple[UsbEndpoint, ...]:
    """Recognize USB endpoints, optionally preserving exact native net identity."""
    reference_key = reference.casefold()
    if reference_key in {item.casefold() for item in observed.dnp_components}:
        return ()
    if not connector and IC_REFERENCE.fullmatch(reference) is None:
        return ()

    symbols = casefolded_unique_index(observed.component_symbols)
    components = casefolded_unique_index(observed.components)
    pin_inventories = casefolded_unique_index(observed.component_pin_numbers)
    functions = casefolded_unique_index(observed.pin_functions)
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    symbol = symbols.get(reference_key)
    component = components.get(reference_key)
    numbers = pin_inventories.get(reference_key)
    if (
        symbol is None
        or component is None
        or not numbers
        or len({number.casefold() for number in numbers}) != len(numbers)
    ):
        return ()

    roles: dict[str | None, dict[str, list[tuple[str, str]]]] = {}
    invalid_groups: set[str | None] = set()
    for raw_number in numbers:
        pin = f"{reference}.{raw_number}"
        pin_key = pin.casefold()
        function = functions.get(pin_key)
        electrical_type = electrical_types.get(pin_key)
        if function is None or electrical_type is None:
            return ()
        identity = usb_data_function_identity(function)
        if identity is not None:
            port_group, side = identity
            group = roles.setdefault(port_group, {"positive": [], "negative": []})
            nets = assignments.nets_by_pin_key.get(pin_key, frozenset())
            if len(nets) != 1:
                invalid_groups.add(port_group)
                continue
            group[side].append((pin, next(iter(nets))))

    reference_pins = usb_endpoint_reference_pins(
        observed,
        reference,
        exact_net_identity=exact_net_identity,
    )
    if not reference_pins:
        return ()
    reference_nets = {
        item.net if exact_net_identity else item.net.casefold() for item in reference_pins
    }
    if len(reference_nets) != 1:
        return ()
    endpoints: list[UsbEndpoint] = []
    for port_group, side_roles in roles.items():
        if port_group in invalid_groups:
            continue
        if not side_roles["positive"] or not side_roles["negative"]:
            continue
        if exact_net_identity:
            positive_nets = {net for _pin, net in side_roles["positive"]}
            negative_nets = {net for _pin, net in side_roles["negative"]}
        else:
            positive_nets = {net.casefold() for _pin, net in side_roles["positive"]}
            negative_nets = {net.casefold() for _pin, net in side_roles["negative"]}
        if len(positive_nets) != 1 or len(negative_nets) != 1:
            continue
        positive_pins = tuple(
            sorted(
                (pin for pin, _net in side_roles["positive"]),
                key=lambda item: (item.casefold(), item),
            )
        )
        negative_pins = tuple(
            sorted(
                (pin for pin, _net in side_roles["negative"]),
                key=lambda item: (item.casefold(), item),
            )
        )
        positive_net = side_roles["positive"][0][1]
        negative_net = side_roles["negative"][0][1]
        same_net = (
            positive_net == negative_net
            if exact_net_identity
            else positive_net.casefold() == negative_net.casefold()
        )
        if same_net:
            continue
        endpoints.append(
            UsbEndpoint(
                reference=reference,
                symbol=symbol,
                footprint=component.footprint,
                positive_pins=positive_pins,
                positive_net=positive_net,
                negative_pins=negative_pins,
                negative_net=negative_net,
                reference_net=reference_pins[0].net,
                reference_pins=reference_pins,
                port_group=port_group,
            )
        )
    return tuple(
        sorted(
            endpoints,
            key=lambda item: (
                item.port_group is not None,
                int(item.port_group) if item.port_group is not None else -1,
            ),
        )
    )


def usb_endpoints(
    references: Iterable[str],
    observed: NetlistContract,
    assignments: UsbPeerPinNetIndex,
    *,
    connector: bool,
    exact_net_identity: bool = False,
) -> tuple[UsbEndpoint, ...]:
    endpoints: list[UsbEndpoint] = []
    for reference in references:
        endpoints.extend(
            usb_endpoint(
                reference,
                observed,
                connector=connector,
                assignments=assignments,
                exact_net_identity=exact_net_identity,
            )
        )
    return tuple(endpoints)


def recognized_usb_data_groups(
    observed: NetlistContract, reference: str
) -> tuple[tuple[str | None, frozenset[str]], ...]:
    groups: dict[str | None, set[str]] = {}
    for pin, function in observed.pin_functions.items():
        pin_reference, separator, _number = pin.rpartition(".")
        if not separator or pin_reference.casefold() != reference.casefold():
            continue
        identity = usb_data_function_identity(function)
        if identity is not None:
            port_group, side = identity
            groups.setdefault(port_group, set()).add(side)
    return tuple(
        (port_group, frozenset(sides))
        for port_group, sides in sorted(
            groups.items(),
            key=lambda item: (
                item[0] is not None,
                int(item[0]) if item[0] is not None else -1,
            ),
        )
    )


def recognized_usb_superspeed_groups(
    observed: NetlistContract, reference: str
) -> tuple[tuple[UsbPeerSignalFamily, frozenset[str]], ...]:
    """Return recognized USB SuperSpeed TX/RX pair families for one endpoint."""
    groups: dict[UsbPeerSignalFamily, set[str]] = {}
    for pin, function in observed.pin_functions.items():
        pin_reference, separator, _number = pin.rpartition(".")
        if not separator or pin_reference.casefold() != reference.casefold():
            continue
        identity = usb_superspeed_function_identity(function)
        if identity is not None:
            family, side = identity
            groups.setdefault(family, set()).add(side)
    order = {"USB SuperSpeed TX": 0, "USB SuperSpeed RX": 1}
    return tuple(
        (family, frozenset(sides))
        for family, sides in sorted(groups.items(), key=lambda item: order[item[0]])
    )


def usb_superspeed_endpoints(
    references: Iterable[str],
    observed: NetlistContract,
    assignments: UsbPeerPinNetIndex,
    *,
    connector: bool,
) -> tuple[UsbEndpoint, ...]:
    """Recognize complete, directly connected SuperSpeed pair families by endpoint."""
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    symbols = casefolded_unique_index(observed.component_symbols)
    components = casefolded_unique_index(observed.components)
    pin_inventories = casefolded_unique_index(observed.component_pin_numbers)
    functions = casefolded_unique_index(observed.pin_functions)
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    endpoints: list[UsbEndpoint] = []
    for reference in references:
        reference_key = reference.casefold()
        if reference_key in dnp_references:
            continue
        if not connector and IC_REFERENCE.fullmatch(reference) is None:
            continue
        symbol = symbols.get(reference_key)
        component = components.get(reference_key)
        numbers = pin_inventories.get(reference_key)
        if symbol is None or component is None or not numbers:
            continue
        pin_functions = {
            f"{reference}.{number}": functions.get(f"{reference}.{number}".casefold())
            for number in numbers
        }
        if any(
            function is None or f"{reference}.{number}".casefold() not in electrical_types
            for number, function in (
                (number, pin_functions[f"{reference}.{number}"]) for number in numbers
            )
        ):
            continue
        reference_pins = usb_endpoint_reference_pins(observed, reference)
        if not reference_pins:
            continue
        grouped: dict[UsbPeerSignalFamily, dict[str, list[str]]] = {}
        for pin, function in pin_functions.items():
            if function is None:
                continue
            identity = usb_superspeed_function_identity(function)
            if identity is None:
                continue
            family, side = identity
            grouped.setdefault(family, {"positive": [], "negative": []})[side].append(pin)
        for family, sides in grouped.items():
            positive_pins = tuple(
                sorted(sides["positive"], key=lambda item: (item.casefold(), item))
            )
            negative_pins = tuple(
                sorted(sides["negative"], key=lambda item: (item.casefold(), item))
            )
            if len(positive_pins) != 1 or len(negative_pins) != 1:
                continue
            positive_nets = assignments.nets_by_pin_key.get(
                positive_pins[0].casefold(), frozenset()
            )
            negative_nets = assignments.nets_by_pin_key.get(
                negative_pins[0].casefold(), frozenset()
            )
            if len(positive_nets) != 1 or len(negative_nets) != 1:
                continue
            positive_net = next(iter(positive_nets))
            negative_net = next(iter(negative_nets))
            if positive_net.casefold() == negative_net.casefold():
                continue
            endpoints.append(
                UsbEndpoint(
                    reference=reference,
                    symbol=symbol,
                    footprint=component.footprint,
                    positive_pins=positive_pins,
                    positive_net=positive_net,
                    negative_pins=negative_pins,
                    negative_net=negative_net,
                    reference_net=reference_pins[0].net,
                    reference_pins=reference_pins,
                    port_group=None,
                    signal_family=family,
                )
            )
    return tuple(
        sorted(
            endpoints,
            key=lambda item: (
                item.reference.casefold(),
                item.reference,
                0 if item.signal_family == "USB SuperSpeed TX" else 1,
            ),
        )
    )
