"""Deterministic checks for explicitly mapped Pierce crystal load networks."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction

from .capacitance_values import parse_capacitance_pf
from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .component_references import is_capacitor_reference
from .crystal_drive_level import bounded_crystal_drive_power, crystal_drive_issue
from .crystal_network_models import (
    CrystalNetworkCoverageEntry,
    CrystalNetworkCoverageReport,
    CrystalNetworkMap,
    CrystalNetworkRequirement,
)
from .crystal_startup_margin import bounded_crystal_startup_ratio, crystal_startup_margin_issue
from .native_exact_pin_evidence import exact_pin_assignments, exact_pin_metadata
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract


def _pin_nets(assignments: Mapping[tuple[str, str], str], pin: str) -> tuple[str, ...]:
    net = assignments.get(native_pin_key(pin))
    return (net,) if net is not None else ()


def _check_identity(
    observed: NetlistContract,
    reference: str,
    expected_value: str | None,
    expected_symbol: str,
    expected_footprint: str,
    expected_part_id: str | None,
) -> tuple[str, ...]:
    issues: list[str] = []
    component = _lookup(observed.components, reference)
    symbol = _lookup(observed.component_symbols, reference)
    if component is None:
        issues.append(f"Mapped component {reference} is missing or ambiguous in the native netlist")
        return tuple(issues)
    if expected_value is not None and component.value != expected_value:
        issues.append(f"{reference} value is {component.value}; expected {expected_value}")
    if symbol != expected_symbol:
        issues.append(f"{reference} symbol is {symbol or '<unknown>'}; expected {expected_symbol}")
    if component.footprint != expected_footprint:
        issues.append(
            f"{reference} footprint is {component.footprint or '<empty>'}; "
            f"expected {expected_footprint}"
        )
    if expected_part_id is not None and component.part_id != expected_part_id:
        issues.append(
            f"{reference} part ID is {component.part_id or '<unknown>'}; expected {expected_part_id}"
        )
    return tuple(issues)


def _entry(
    requirement: CrystalNetworkRequirement,
    observed: NetlistContract,
) -> CrystalNetworkCoverageEntry:
    issues: list[str] = []
    components = (
        (
            requirement.oscillator_reference,
            requirement.expected_oscillator_value,
            requirement.expected_oscillator_symbol,
            requirement.expected_oscillator_footprint,
            requirement.expected_oscillator_part_id,
        ),
        (
            requirement.resonator_reference,
            requirement.expected_resonator_value,
            requirement.expected_resonator_symbol,
            requirement.expected_resonator_footprint,
            requirement.expected_resonator_part_id,
        ),
        *(
            (cap.reference, None, cap.expected_symbol, cap.expected_footprint, cap.expected_part_id)
            for cap in requirement.load_capacitors
        ),
    )
    for reference, value, symbol, footprint, part_id in components:
        issues.extend(_check_identity(observed, reference, value, symbol, footprint, part_id))

    expected_functions = {
        pin: function
        for pin, function in (
            (requirement.oscillator_input_pin, requirement.expected_oscillator_input_function),
            (requirement.oscillator_output_pin, requirement.expected_oscillator_output_function),
        )
        if function is not None
    }
    observed_functions: dict[str, str] = {}
    for pin, expected in expected_functions.items():
        actual = exact_pin_metadata(observed.pin_functions, pin)
        if actual is not None:
            observed_functions[pin] = actual
        if actual != expected:
            issues.append(f"{pin} function is {actual or '<unknown>'}; expected {expected}")

    fitted = {reference.casefold() for reference in observed.dnp_components}
    not_fitted = sorted(reference for reference, *_ in components if reference.casefold() in fitted)
    if not_fitted:
        issues.append(f"Mapped crystal network components are marked DNP: {', '.join(not_fitted)}")

    pins = (
        requirement.oscillator_input_pin,
        requirement.oscillator_output_pin,
        requirement.resonator_input_pin,
        requirement.resonator_output_pin,
        *(
            pin
            for cap in requirement.load_capacitors
            for pin in (cap.signal_pin, cap.reference_pin)
        ),
    )
    assignments = exact_pin_assignments(observed)
    node_nets = {pin: _pin_nets(assignments, pin) for pin in pins}
    extra_capacitors: tuple[str, ...] = ()
    extra_capacitor_pin_nets: dict[str, tuple[str, ...]] = {}
    open_pins = {
        native_pin_key(pin)
        for pins in observed.unconnected_nets.values()
        for pin in pins
        if is_native_pin_reference(pin)
    }
    for pin in pins:
        if native_pin_key(pin) in open_pins:
            issues.append(f"Mapped pin {pin} is explicitly unconnected in native evidence")
        inventory = _lookup(observed.component_pin_numbers, native_pin_key(pin)[0])
        in_inventory = (
            None
            if inventory is None or len(set(inventory)) != len(inventory)
            else native_pin_key(pin)[1] in inventory
        )
        if in_inventory is None:
            issues.append(f"Native pin inventory is unavailable for {pin}")
        elif not in_inventory:
            issues.append(f"Mapped pin {pin} is absent from the native component pin inventory")
        if len(node_nets[pin]) != 1:
            assignment = "unconnected" if not node_nets[pin] else "assigned to multiple nets"
            issues.append(f"Mapped pin {pin} is {assignment}")

    if all(len(node_nets[pin]) == 1 for pin in pins):
        input_net = node_nets[requirement.oscillator_input_pin][0]
        output_net = node_nets[requirement.oscillator_output_pin][0]
        resonator_input_net = node_nets[requirement.resonator_input_pin][0]
        resonator_output_net = node_nets[requirement.resonator_output_pin][0]
        capacitor_signal_nets = [
            node_nets[cap.signal_pin][0] for cap in requirement.load_capacitors
        ]
        capacitor_reference_nets = [
            node_nets[cap.reference_pin][0] for cap in requirement.load_capacitors
        ]
        if input_net.casefold() == output_net.casefold():
            issues.append("Mapped oscillator input and output pins share one net")
        if resonator_input_net.casefold() != input_net.casefold():
            issues.append(
                f"Resonator pin {requirement.resonator_input_pin} does not connect to "
                f"oscillator input {requirement.oscillator_input_pin}"
            )
        if resonator_output_net.casefold() != output_net.casefold():
            issues.append(
                f"Resonator pin {requirement.resonator_output_pin} does not connect to "
                f"oscillator output {requirement.oscillator_output_pin}"
            )
        if {net.casefold() for net in capacitor_signal_nets} != {
            input_net.casefold(),
            output_net.casefold(),
        }:
            issues.append(
                "The two load-capacitor signal pins do not span oscillator input and output"
            )
        for cap, net in zip(requirement.load_capacitors, capacitor_signal_nets, strict=True):
            expected_node = input_net if cap.oscillator_node == "input" else output_net
            if cap.oscillator_node is not None and net.casefold() != expected_node.casefold():
                issues.append(
                    f"{cap.reference} signal pin must connect to the oscillator {cap.oscillator_node}"
                )
        if any(
            net.casefold() != requirement.reference_net.casefold()
            for net in capacitor_reference_nets
        ):
            issues.append(
                f"Load-capacitor reference pins do not both connect to {requirement.reference_net}"
            )
        if requirement.reference_net.casefold() in {input_net.casefold(), output_net.casefold()}:
            issues.append(
                "The declared reference net is also assigned to an oscillator signal node"
            )
        mapped_references = {reference.casefold() for reference, *_ in components}
        dnp_references = {reference.casefold() for reference in observed.dnp_components}
        unlisted: list[str] = []
        for reference, component in observed.components.items():
            if reference.casefold() in mapped_references or reference.casefold() in dnp_references:
                continue
            if (
                not is_capacitor_reference(reference)
                and not is_capacitor_symbol(_lookup(observed.component_symbols, reference) or "")
                and parse_capacitance_pf(component.value) is None
            ):
                continue
            inventory = _lookup(observed.component_pin_numbers, reference)
            if inventory is None or len(inventory) != 2:
                continue
            assigned = tuple(
                _pin_nets(assignments, f"{reference}.{number}") for number in inventory
            )
            if any(len(nets) != 1 for nets in assigned):
                continue
            normalized = {nets[0].casefold() for nets in assigned}
            signal_nodes = {input_net.casefold(), output_net.casefold()}
            reference_branch = (
                requirement.reference_net.casefold() in normalized
                and len(normalized) == 2
                and len(normalized & signal_nodes) == 1
            )
            signal_bridge = len(signal_nodes) == 2 and normalized == signal_nodes
            if reference_branch or signal_bridge:
                unlisted.append(reference)
                extra_capacitor_pin_nets[reference] = tuple(
                    f"{reference}.{number} -> {nets[0]}"
                    for number, nets in zip(inventory, assigned, strict=True)
                )
        extra_capacitors = tuple(sorted(unlisted, key=str.casefold))
        for reference in extra_capacitors:
            issues.append(
                f"Potential unlisted load capacitor {reference} connects oscillator nodes "
                f"or an oscillator node to the reference net"
            )

    capacitance_values: dict[str, Decimal] = {}
    for cap in requirement.load_capacitors:
        component = _lookup(observed.components, cap.reference)
        if component is None:
            continue
        capacitance = parse_capacitance_pf(component.value)
        if capacitance is None:
            issues.append(
                f"{cap.reference} value {component.value!r} is not a supported explicit "
                "capacitance spelling"
            )
            continue
        capacitance_values[cap.reference] = capacitance
        minimum = Decimal(str(cap.minimum_nominal_capacitance_pf))
        maximum = Decimal(str(cap.maximum_nominal_capacitance_pf))
        if not minimum <= capacitance <= maximum:
            issues.append(
                f"{cap.reference} nominal value is {capacitance} pF; reviewed range is "
                f"{minimum}–{maximum} pF"
            )

    calculated_minimum: Fraction | None = None
    calculated_maximum: Fraction | None = None
    if len(capacitance_values) == 2:
        values = tuple(
            Fraction(capacitance_values[cap.reference]) for cap in requirement.load_capacitors
        )
        tolerances = tuple(
            Fraction(str(cap.tolerance_percent or 0)) / 100 for cap in requirement.load_capacitors
        )
        low = tuple(
            value * (1 - tolerance) for value, tolerance in zip(values, tolerances, strict=True)
        )
        high = tuple(
            value * (1 + tolerance) for value, tolerance in zip(values, tolerances, strict=True)
        )
        calculated_minimum = low[0] * low[1] / (low[0] + low[1]) + Fraction(
            str(requirement.minimum_stray_capacitance_pf)
        )
        calculated_maximum = high[0] * high[1] / (high[0] + high[1]) + Fraction(
            str(requirement.maximum_stray_capacitance_pf)
        )

    drive_power = None
    drive_issue = None
    if requirement.drive_level is not None and not issues:
        try:
            drive_power = bounded_crystal_drive_power(requirement.drive_level)
            drive_issue = crystal_drive_issue(requirement.drive_level)
        except (ValueError, OverflowError):
            issues.append("Crystal drive power exceeds supported numeric range")
    startup_ratio = None
    startup_issue = None
    if requirement.startup_margin is not None and not issues:
        try:
            startup_ratio = bounded_crystal_startup_ratio(requirement.startup_margin)
            startup_issue = crystal_startup_margin_issue(requirement.startup_margin)
        except (ValueError, OverflowError):
            issues.append("Crystal startup margin exceeds supported numeric range")
    if issues:
        status = "INCOMPLETE"
    elif calculated_minimum is None or calculated_maximum is None:
        status = "INCOMPLETE"
        issues.append(
            "Both mapped load-capacitor nominal values are required for the load estimate"
        )
    elif calculated_minimum < Fraction(
        str(requirement.minimum_target_load_pf)
    ) or calculated_maximum > Fraction(str(requirement.maximum_target_load_pf)):
        status = "OUT_OF_RANGE"
        issues.append(
            f"Calculated nominal load range {float(calculated_minimum):g}–{float(calculated_maximum):g} pF is "
            f"outside the reviewed target {requirement.minimum_target_load_pf}–"
            f"{requirement.maximum_target_load_pf} pF"
        )
    elif startup_issue is not None or drive_issue is not None:
        status = "OUT_OF_RANGE"
    else:
        status = "COMPLETE"

    if drive_issue is not None:
        issues.append(drive_issue)
    if startup_issue is not None:
        issues.append(startup_issue)

    return CrystalNetworkCoverageEntry(
        oscillator_reference=requirement.oscillator_reference,
        resonator_reference=requirement.resonator_reference,
        load_capacitor_references=tuple(cap.reference for cap in requirement.load_capacitors),
        extra_capacitor_references=extra_capacitors,
        extra_capacitor_pin_nets=extra_capacitor_pin_nets,
        status=status,
        node_nets=node_nets,
        capacitance_pf={reference: float(value) for reference, value in capacitance_values.items()},
        capacitor_tolerance_percent={
            cap.reference: cap.tolerance_percent
            for cap in requirement.load_capacitors
            if cap.tolerance_percent is not None
        },
        capacitor_tolerance_basis={
            cap.reference: cap.tolerance_basis
            for cap in requirement.load_capacitors
            if cap.tolerance_basis is not None
        },
        capacitor_oscillator_nodes={
            cap.reference: cap.oscillator_node
            for cap in requirement.load_capacitors
            if cap.oscillator_node is not None
        },
        expected_part_ids={
            reference: part_id for reference, _, _, _, part_id in components if part_id is not None
        },
        observed_part_ids={
            reference: component.part_id
            for reference, _, _, _, part_id in components
            if part_id is not None
            and (component := _lookup(observed.components, reference)) is not None
            and component.part_id is not None
        },
        expected_oscillator_functions=expected_functions,
        observed_oscillator_functions=observed_functions,
        calculated_minimum_load_pf=(
            None if calculated_minimum is None else float(calculated_minimum)
        ),
        calculated_maximum_load_pf=(
            None if calculated_maximum is None else float(calculated_maximum)
        ),
        target_minimum_load_pf=requirement.minimum_target_load_pf,
        target_maximum_load_pf=requirement.maximum_target_load_pf,
        minimum_stray_capacitance_pf=requirement.minimum_stray_capacitance_pf,
        maximum_stray_capacitance_pf=requirement.maximum_stray_capacitance_pf,
        drive_level=requirement.drive_level,
        calculated_drive_power_w=drive_power,
        startup_margin=requirement.startup_margin,
        calculated_startup_margin_ratio=startup_ratio,
        basis=requirement.basis,
        issues=tuple(issues),
    )


def scan_crystal_network_map(
    requirement_map: CrystalNetworkMap,
    observed: NetlistContract,
    netlist_sha256: str,
) -> CrystalNetworkCoverageReport:
    """Compare every authored network with one exact native netlist export."""
    entries = tuple(_entry(requirement, observed) for requirement in requirement_map.networks)
    status = "INCOMPLETE" if any(entry.status == "INCOMPLETE" for entry in entries) else "COMPLETE"
    return CrystalNetworkCoverageReport(
        status=status,
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
