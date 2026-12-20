"""Project-authored power-path comparisons against native netlist evidence."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .native_pin_evidence import exact_native_pin_assignments, reliable_native_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    NetlistPinNetIndex,
    ambiguous_native_pin_spellings,
    connected_pin_net_index,
    native_open_pins,
    netlist_pin_net_assignments,
)
from .power_path_diode_direction import diode_direction_issues
from .power_path_models import PowerPathEndpointRequirement, PowerPathMap, PowerPathRequirement
from .power_path_parallel_diodes import parallel_diode_issues
from .power_path_resistive_bypass import low_resistance_bypass_issues
from .power_path_topology import mapped_power_spans
from .power_pin_signatures import PowerPinSignatureIndex


@dataclass(frozen=True, slots=True)
class PowerPathMismatch:
    path_id: str
    basis: str
    start_pin: str
    start_net: str
    end_pin: str
    end_net: str
    elements: tuple[str, ...]
    issues: tuple[str, ...]


def _pin_nets(index: NetlistPinNetIndex, pin: str) -> tuple[str, ...]:
    return tuple(sorted(index.get(pin.casefold(), ())))


def _component_issues(
    observed: NetlistContract,
    reference: str,
    expected_symbol: str,
    expected_footprint: str,
    pins: tuple[tuple[str, str], ...],
    signatures: PowerPinSignatureIndex,
    expected_pin_count: int | None = None,
    expected_part_id: str | None = None,
    expected_pin_function: str | None = None,
    expected_pin_electrical_type: str | None = None,
    expected_value: str | None = None,
) -> list[str]:
    issues: list[str] = []
    component = _lookup(observed.components, reference)
    if component is None:
        issues.append(f"{reference} is absent or ambiguous in the native netlist")
    elif component.footprint != expected_footprint:
        issues.append(
            f"{reference} footprint is {component.footprint or '<empty>'}; "
            f"expected {expected_footprint}"
        )
    if expected_value is not None:
        actual_value = None if component is None else component.value
        if actual_value != expected_value:
            issues.append(
                f"{reference} value is {actual_value or '<missing>'}; expected {expected_value}"
            )
    if expected_part_id is not None:
        actual_part_id = None if component is None else component.part_id
        if actual_part_id is None or actual_part_id.casefold() != expected_part_id.casefold():
            issues.append(
                f"{reference} PART_ID is {actual_part_id or '<missing>'}; "
                f"expected {expected_part_id}"
            )

    symbol = _lookup(observed.component_symbols, reference)
    if symbol != expected_symbol:
        issues.append(f"{reference} symbol is {symbol or '<unknown>'}; expected {expected_symbol}")
    if reference.casefold() in {item.casefold() for item in observed.dnp_components}:
        issues.append(f"{reference} is marked DNP but the mapped path requires it fitted")

    pin_numbers = _lookup(observed.component_pin_numbers, reference)
    if pin_numbers is None:
        issues.append(f"{reference} native pin inventory is unavailable or ambiguous")
    else:
        if expected_pin_count is not None and len(pin_numbers) != expected_pin_count:
            issues.append(
                f"{reference} has {len(pin_numbers)} native pins; "
                f"expected {expected_pin_count} for a mapped two-terminal element"
            )
        actual_numbers = set(pin_numbers)
        if len(actual_numbers) != len(pin_numbers):
            issues.append(f"{reference} native pin inventory contains duplicate numbers")
        open_pins = native_open_pins(observed)
        connected = connected_pin_net_index(observed)
        occurrences = netlist_pin_net_assignments(observed)
        ambiguous = ambiguous_native_pin_spellings(observed)
        reliable = exact_native_pin_assignments(observed)
        for pin, expected_net in pins:
            if pin.casefold() in ambiguous or len(occurrences.get(pin.casefold(), ())) > 1:
                issues.append(f"{pin} native pin assignment is repeated or ambiguous")
                continue
            electrical_type = _lookup(observed.pin_electrical_types, pin)
            if electrical_type is not None and electrical_type.casefold() == "no_connect":
                issues.append(f"{pin} native electrical type is no_connect")
                continue
            number = pin.rsplit(".", 1)[1]
            if pin.casefold() in open_pins:
                issues.append(f"{pin} is explicitly unconnected in native evidence")
                continue
            if number not in actual_numbers:
                issues.append(f"{pin} is absent from the native pin inventory")
                continue
            actual_nets = _pin_nets(connected, pin)
            if actual_nets == (expected_net,) and reliable.get(native_pin_key(pin)) != expected_net:
                issues.append(f"{pin} native pin evidence is inconsistent")
                continue
            if actual_nets != (expected_net,):
                assigned = ", ".join(actual_nets) if actual_nets else "unconnected"
                issues.append(f"{pin} is assigned to {assigned}; expected {expected_net}")
    issues.extend(
        signatures.issues(
            pins[0][0],
            expected_pin_function,
            expected_pin_electrical_type,
            endpoint=True,
        )
    )
    return issues


def _forbidden_bypass_issues(path: PowerPathRequirement, observed: NetlistContract) -> list[str]:
    issues: list[str] = []
    dnp = {reference.casefold() for reference in observed.dnp_components}
    spans = mapped_power_spans(path)
    reliable = reliable_native_pin_assignments(observed)
    for reference in path.forbidden_bypass_references:
        if reference.casefold() in dnp:
            continue
        matches = tuple(
            key for key in observed.components if key.casefold() == reference.casefold()
        )
        if not matches:
            continue
        if len(matches) != 1:
            issues.append(f"{reference} bypass component identity is ambiguous")
            continue
        numbers = _lookup(observed.component_pin_numbers, reference)
        if numbers is None or len(numbers) != 2 or len({n.casefold() for n in numbers}) != 2:
            issues.append(f"{reference} bypass pin inventory is unavailable or not two-terminal")
            continue
        assignments = tuple(reliable.get(f"{reference}.{number}".casefold()) for number in numbers)
        if any(net is None for net in assignments):
            issues.append(f"{reference} bypass pin assignments are incomplete or ambiguous")
            continue
        assigned = {net for net in assignments if net is not None}
        for first, second in spans:
            if assigned == {first, second}:
                issues.append(
                    f"{reference} bridges {first} and {second}; the mapped series path is bypassed"
                )
                break
    return issues


def power_path_endpoint_issues(
    endpoint: PowerPathEndpointRequirement,
    observed: NetlistContract,
    signatures: PowerPinSignatureIndex | None = None,
) -> tuple[str, ...]:
    """Check a reviewed endpoint against native component and pin evidence."""
    return tuple(
        _component_issues(
            observed,
            endpoint.reference,
            endpoint.symbol,
            endpoint.footprint,
            ((endpoint.pin, endpoint.net),),
            signatures or PowerPinSignatureIndex(observed),
            expected_part_id=endpoint.part_id,
            expected_pin_function=endpoint.pin_function,
            expected_pin_electrical_type=endpoint.pin_electrical_type,
            expected_value=endpoint.value,
        )
    )


def _path_issues(
    path: PowerPathRequirement, observed: NetlistContract, signatures: PowerPinSignatureIndex
) -> tuple[str, ...]:
    issues: list[str] = []
    for endpoint in (path.start, path.end):
        issues.extend(power_path_endpoint_issues(endpoint, observed, signatures))
    for element in path.elements:
        issues.extend(diode_direction_issues(element, observed))
        issues.extend(
            _component_issues(
                observed,
                element.reference,
                element.symbol,
                element.footprint,
                (
                    (element.side_a_pin, element.side_a_net),
                    (element.side_b_pin, element.side_b_net),
                ),
                signatures,
                expected_pin_count=2,
                expected_part_id=element.part_id,
                expected_value=element.value,
            )
        )
        issues.extend(
            signatures.issues(
                element.side_a_pin,
                element.side_a_function,
                element.side_a_electrical_type,
            )
        )
        issues.extend(
            signatures.issues(
                element.side_b_pin,
                element.side_b_function,
                element.side_b_electrical_type,
            )
        )
    issues.extend(parallel_diode_issues(path, observed))
    issues.extend(_forbidden_bypass_issues(path, observed))
    issues.extend(low_resistance_bypass_issues(path, observed))
    return tuple(issues)


def power_path_mismatches(
    path_map: PowerPathMap, observed: NetlistContract
) -> tuple[PowerPathMismatch, ...]:
    """Compare exact authored path identities and pin/net assignments with a netlist."""
    signatures = PowerPinSignatureIndex(observed)
    mismatches: list[PowerPathMismatch] = []
    for path in path_map.paths:
        issues = _path_issues(path, observed, signatures)
        if not issues:
            continue
        mismatches.append(
            PowerPathMismatch(
                path_id=path.id,
                basis=path.basis,
                start_pin=path.start.pin,
                start_net=path.start.net,
                end_pin=path.end.pin,
                end_net=path.end.net,
                elements=tuple(
                    f"{item.reference} ({item.side_a_pin}@{item.side_a_net} → "
                    f"{item.side_b_pin}@{item.side_b_net})"
                    for item in path.elements
                ),
                issues=issues,
            )
        )
    return tuple(mismatches)
