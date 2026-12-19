"""Recognize digital peer roles and voltage-named supply clues."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal

from .casefold_mapping_lookup import casefolded_unique_index, lookup_unique_casefold
from .digital_peer_voltage_models import DigitalPeerPinRequirement, DigitalPeerVoltageAnalysis
from .digital_peer_voltage_types import (
    DigitalPeerLink,
    DigitalPeerPinAssignmentIndex,
    VoltageNamedRail,
)
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index
from .pin_complete_inventory import incomplete_symbol_references
from .return_nets import is_return_like_net_name
from .serial_participants import serial_function_role_and_channel

IC_REFERENCE = re.compile(r"^(?:U|IC)[0-9]+$", re.IGNORECASE)

_SPI_CLOCK = frozenset({"sck", "sclk"})

_SPI_DATA = frozenset({"mosi", "sdi", "copi", "miso", "sdo", "cipo"})

_SPI_SELECT = frozenset({"cs", "csn", "ncs", "nss", "ss", "ssel", "ce0", "ce1"})

_SPI_FUNCTIONS = _SPI_CLOCK | _SPI_DATA | _SPI_SELECT

OUTPUT_TYPES = frozenset({"output", "tri_state", "bidirectional"})

INPUT_TYPES = frozenset({"input", "bidirectional"})

_RAIL_TOKEN = re.compile(
    r"(?<![A-Z0-9+-])\+?(?P<whole>\d+)"
    r"(?:V(?P<suffix_fraction>\d+)|\.(?P<decimal_fraction>\d+)V|V)"
    r"(?![A-Z0-9])",
    re.IGNORECASE,
)


def canonical_spi_function(value: str) -> str:
    function = re.sub(r"[^a-z0-9]", "", value.casefold())
    if function.startswith("spi"):
        function = function[3:].lstrip("0123456789")
    return function


def interface_and_role(
    value: str,
) -> tuple[Literal["SPI", "serial"], str | None] | None:
    if canonical_spi_function(value) in _SPI_FUNCTIONS:
        return "SPI", None
    role_channel = serial_function_role_and_channel(value)
    if role_channel is not None:
        return "serial", role_channel[0]
    return None


def nominal_voltage_from_net_name(name: str) -> Decimal | None:
    """Read only explicit positive-voltage tokens; names remain review clues."""
    matches = tuple(_RAIL_TOKEN.finditer(name))
    if len(matches) != 1:
        return None
    match = matches[0]
    whole = Decimal(match.group("whole"))
    suffix_fraction = match.group("suffix_fraction")
    decimal_fraction = match.group("decimal_fraction")
    fraction = suffix_fraction or decimal_fraction
    if fraction is not None:
        whole += Decimal(fraction).scaleb(-len(fraction))
    if whole <= 0:
        return None
    return whole.normalize()


def pin_assignment_index(
    observed: NetlistContract,
) -> DigitalPeerPinAssignmentIndex:
    pin_nets = connected_pin_net_index(observed)
    reliable = reliable_native_pin_assignments(observed)
    references = casefolded_unique_index(
        {reference: reference for reference in observed.components}
    )
    symbols = casefolded_unique_index(observed.component_symbols)
    return DigitalPeerPinAssignmentIndex(
        net_names_by_pin_key={
            pin_key: frozenset(net_names)
            for pin_key, net_names in pin_nets.items()
            if pin_key in reliable
        },
        canonical_references_by_key=references,
        symbols_by_reference_key=symbols,
    )


def is_return_assignment(net: str, function: str) -> bool:
    """Recognize return labels and functions with optional trailing pin indices."""
    return any(
        is_return_like_net_name(re.sub(r"\d+$", "", value.strip())) for value in (net, function)
    )


def unambiguous_voltage_named_supply(
    reference: str,
    observed: NetlistContract,
    assignments: DigitalPeerPinAssignmentIndex,
) -> VoltageNamedRail | None:
    """Require complete native pin types and exactly one assigned positive rail."""
    if incomplete_symbol_references(observed, (reference,)):
        return None
    pin_numbers = lookup_unique_casefold(observed.component_pin_numbers, reference)
    if not pin_numbers or len({number.casefold() for number in pin_numbers}) != len(pin_numbers):
        return None

    types = casefolded_unique_index(observed.pin_electrical_types)
    functions = casefolded_unique_index(observed.pin_functions)
    reliable = reliable_native_pin_assignments(observed)
    if any(f"{reference}.{number}".casefold() not in types for number in pin_numbers):
        return None

    assigned_positive: dict[str, Decimal] = {}
    found_power_input = False
    for number in pin_numbers:
        pin = f"{reference}.{number}"
        if (types.get(pin.casefold()) or "").casefold() != "power_in":
            continue
        found_power_input = True
        if pin.casefold() not in reliable:
            return None
        nets = assignments.net_names_by_pin_key.get(pin.casefold(), frozenset())
        if len(nets) != 1:
            return None
        net = next(iter(nets))
        if is_return_assignment(net, functions.get(pin.casefold(), "")):
            if nominal_voltage_from_net_name(net) is not None:
                return None
            continue
        nominal = nominal_voltage_from_net_name(net)
        if nominal is None:
            return None
        assigned_positive[net] = nominal

    if not found_power_input or len(assigned_positive) != 1:
        return None
    net, voltage = next(iter(assigned_positive.items()))
    return VoltageNamedRail(net=net, voltage_v=voltage)


def endpoint_matches_native(
    endpoint: DigitalPeerPinRequirement,
    observed: NetlistContract,
    assignments: DigitalPeerPinAssignmentIndex,
) -> bool:
    reference = endpoint.reference
    reference_key = reference.casefold()
    canonical_reference = assignments.canonical_references_by_key.get(reference_key)
    if canonical_reference is None or canonical_reference.casefold() in {
        item.casefold() for item in observed.dnp_components
    }:
        return False
    component = lookup_unique_casefold(observed.components, reference)
    if (
        component is None
        or assignments.symbols_by_reference_key.get(reference_key) != endpoint.symbol
        or component.footprint != endpoint.footprint
    ):
        return False
    pin = endpoint.pin
    net = endpoint.net
    return assignments.net_names_by_pin_key.get(pin.casefold(), frozenset()) == frozenset({net})


def fully_mapped_link(
    link: DigitalPeerLink,
    analysis: DigitalPeerVoltageAnalysis | None,
    observed: NetlistContract,
    assignments: DigitalPeerPinAssignmentIndex,
) -> bool:
    return fully_mapped_endpoint_pair(
        output_reference=link.output_reference,
        output_pin=link.output_pin,
        input_reference=link.input_reference,
        input_pin=link.input_pin,
        net=link.net,
        analysis=analysis,
        observed=observed,
        assignments=assignments,
    )


def fully_mapped_endpoint_pair(
    *,
    output_reference: str,
    output_pin: str,
    input_reference: str,
    input_pin: str,
    net: str,
    analysis: DigitalPeerVoltageAnalysis | None,
    observed: NetlistContract,
    assignments: DigitalPeerPinAssignmentIndex,
) -> bool:
    """Match one fully sourced exact output/input pair to current native pins."""
    if analysis is None:
        return False
    for reviewed in analysis.links:
        output_limits = reviewed.output_limits
        input_limits = reviewed.input_limits
        driver = reviewed.driver
        receiver = reviewed.receiver
        if output_limits is None or input_limits is None:
            continue
        if (
            driver.reference.casefold() != output_reference.casefold()
            or driver.pin.casefold() != output_pin.casefold()
            or receiver.reference.casefold() != input_reference.casefold()
            or receiver.pin.casefold() != input_pin.casefold()
            or driver.net != net
            or receiver.net != net
        ):
            continue
        if endpoint_matches_native(driver, observed, assignments) and endpoint_matches_native(
            receiver, observed, assignments
        ):
            return True
    return False
