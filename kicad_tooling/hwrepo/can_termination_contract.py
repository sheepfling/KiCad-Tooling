"""Can termination contract for deterministic KiCad bus analysis."""

from __future__ import annotations

from .can_split_termination import split_can_termination_paths
from .can_termination_models import (
    CanTerminationAnalysis,
)
from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    assigned_pin_numbers_by_reference,
    connected_pin_net_index,
    native_open_pins,
    native_two_pin_nets,
    netlist_pin_inventory_contains,
    netlist_pin_net_index,
)
from .resistor_array_paths import (
    ResistorArrayNetlistEvidence,
    resistor_array_channel_issue,
    resistor_array_component_issues,
)
from .resistor_paths import (
    RESISTOR_REFERENCE_PATTERN,
    direct_resistors,
    resistance_ohms,
)
from .split_termination_capacitor_check import split_termination_capacitor_check


def can_termination_checks(
    spec: CanTerminationAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare exact authored CAN termination paths with a native netlist."""
    resistors = direct_resistors(observed, require_device_r_symbol=True)
    array_evidence = ResistorArrayNetlistEvidence.from_netlist(observed)
    resistors_by_reference = {item.reference.casefold(): item for item in resistors}
    components = casefolded_unique_index(
        {reference: (reference, item) for reference, item in observed.components.items()}
    )
    symbols = casefolded_unique_index(observed.component_symbols)
    reliable = reliable_native_pin_assignments(observed)
    connected = connected_pin_net_index(observed)
    assigned_numbers = assigned_pin_numbers_by_reference(netlist_pin_net_index(observed))
    dnp = {reference.casefold() for reference in observed.dnp_components}
    pin_nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin, set()).add(net)
    component_pins: dict[str, set[str]] = {}
    for pin in set(observed.pin_functions) | set(pin_nets):
        component_pins.setdefault(pin.rsplit(".", 1)[0].casefold(), set()).add(pin)
    open_pins = native_open_pins(observed)

    results: list[ElectricalCheck] = []
    for bus in spec.buses:
        pin_failures: list[str] = []
        for label, required_net, pins in (
            ("CANH", bus.high_net, bus.high_pins),
            ("CANL", bus.low_net, bus.low_pins),
        ):
            for pin in pins:
                if pin.casefold() in open_pins:
                    pin_failures.append(f"{label} pin {pin} is explicitly reported unconnected")
                    continue
                if netlist_pin_inventory_contains(observed, pin) is not True:
                    pin_failures.append(
                        f"{label} pin {pin} is absent from the native symbol pin inventory"
                    )
                    continue
                assigned = pin_nets.get(pin, set())
                if assigned != {required_net}:
                    nets = ", ".join(sorted(assigned)) if assigned else "unconnected"
                    pin_failures.append(
                        f"{label} pin {pin} is assigned to {nets}; expected {required_net}"
                    )
        results.append(
            ElectricalCheck(
                id=f"can-termination/{bus.id}/signal-pins",
                status="FAIL" if pin_failures else "PASS",
                detail=(
                    "; ".join(pin_failures)
                    if pin_failures
                    else f"Declared CANH/CANL pins are assigned to {bus.high_net}/{bus.low_net}."
                ),
            )
        )
        expected_direct = {
            reference.casefold()
            for endpoint in bus.endpoints
            if endpoint.topology == "direct"
            for reference in (
                *(item.reference for item in endpoint.resistors),
                *(item.reference for item in endpoint.resistor_arrays),
            )
        }
        actual_direct = tuple(
            item
            for item in resistors
            if {item.first_net, item.second_net} == {bus.high_net, bus.low_net}
        )
        unlisted_direct = tuple(
            item for item in actual_direct if item.reference.casefold() not in expected_direct
        )
        results.append(
            ElectricalCheck(
                id=f"can-termination/{bus.id}/unlisted-direct",
                status="FAIL" if unlisted_direct else "PASS",
                detail=(
                    "Unlisted direct resistors across the declared CAN nets: "
                    + ", ".join(
                        f"{item.reference}={item.resistance_ohms:g}Ω" for item in unlisted_direct
                    )
                    if unlisted_direct
                    else f"No unlisted direct resistor across {bus.high_net} and {bus.low_net}."
                ),
            )
        )
        declared_split_paths = tuple(
            frozenset(item.reference.casefold() for item in endpoint.resistors)
            for endpoint in bus.endpoints
            if endpoint.topology == "split" and endpoint.resistors
        )
        unlisted_split = tuple(
            path
            for path in split_can_termination_paths(observed, bus.high_net, bus.low_net)
            if path.resistance is not None
            and 108 <= path.resistance <= 132
            and frozenset(ref.casefold() for ref in path.references) not in declared_split_paths
        )
        results.append(
            ElectricalCheck(
                id=f"can-termination/{bus.id}/unlisted-split",
                status="FAIL" if unlisted_split else "PASS",
                detail=(
                    "Unlisted split CAN termination paths: "
                    + ", ".join("/".join(path.references) for path in unlisted_split)
                    if unlisted_split
                    else "No unlisted two-leg 108–132 Ω termination path was found."
                ),
            )
        )
        for endpoint in bus.endpoints:
            base_id = f"can-termination/{bus.id}/{endpoint.id}"
            if endpoint.topology == "external":
                results.append(
                    ElectricalCheck(
                        id=f"{base_id}/external-evidence",
                        status="NOT_APPLICABLE",
                        detail=(
                            f"External termination is explicitly declared for endpoint {endpoint.id}: "
                            f"{endpoint.basis}. A schematic netlist cannot verify remote hardware."
                        ),
                    )
                )
                if endpoint.expected_dnp_resistors:
                    failures: list[str] = []
                    for reference in endpoint.expected_dnp_resistors:
                        key = reference.casefold()
                        component_entry = components.get(key)
                        if component_entry is None:
                            failures.append(f"{reference} is absent from the netlist")
                            continue
                        _, component = component_entry
                        if key not in dnp:
                            failures.append(f"{reference} is fitted, expected DNP")
                        if symbols.get(key) != "Device:R":
                            failures.append(f"{reference} is not a native Device:R resistor")
                        if (
                            native_two_pin_nets(
                                observed, reference, connected, assigned_numbers, reliable=reliable
                            )
                            is None
                        ):
                            failures.append(
                                f"{reference} lacks complete unambiguous native pin inventory"
                            )
                        if RESISTOR_REFERENCE_PATTERN.fullmatch(reference) is None:
                            failures.append(f"{reference} is not a recognized resistor reference")
                        value = resistance_ohms(component.value)
                        if value is None or value <= 0:
                            failures.append(
                                f"{reference} has no recognized positive resistor value"
                            )
                        pins = component_pins.get(key, set())
                        assigned_nets = [pin_nets.get(pin, set()) for pin in pins]
                        known_pin_numbers = observed.component_pin_numbers.get(component_entry[0])
                        if (
                            len(pins) != 2
                            or (known_pin_numbers is not None and len(known_pin_numbers) != 2)
                            or any(len(nets) != 1 for nets in assigned_nets)
                            or {next(iter(nets)) for nets in assigned_nets if len(nets) == 1}
                            != {bus.high_net, bus.low_net}
                        ):
                            failures.append(
                                f"{reference} does not map exactly across {bus.high_net}/{bus.low_net}"
                            )
                    results.append(
                        ElectricalCheck(
                            id=f"{base_id}/dnp-options",
                            status="FAIL" if failures else "PASS",
                            detail=(
                                "; ".join(failures)
                                if failures
                                else "Expected DNP termination option(s) are present across the declared CAN nets: "
                                + ", ".join(endpoint.expected_dnp_resistors)
                                + "."
                            ),
                        )
                    )
                continue

            path_details: list[str] = []
            failures = []
            observed_total = 0.0
            for requirement in endpoint.resistors:
                resistor = resistors_by_reference.get(requirement.reference.casefold())
                if resistor is None:
                    if requirement.reference.casefold() in dnp:
                        failures.append(f"{requirement.reference} is DNP but must be fitted")
                    elif requirement.reference.casefold() not in components:
                        failures.append(f"{requirement.reference} is absent from the netlist")
                    else:
                        failures.append(
                            f"{requirement.reference} is not a recognized fitted two-terminal resistor"
                        )
                    continue
                observed_total += resistor.resistance_ohms
                actual_path = {resistor.first_net, resistor.second_net}
                expected_path = {requirement.first_net, requirement.second_net}
                if actual_path != expected_path:
                    failures.append(
                        f"{requirement.reference} connects {resistor.first_net}/{resistor.second_net}, "
                        f"expected {requirement.first_net}/{requirement.second_net}"
                    )
                if (
                    not requirement.minimum_ohms
                    <= resistor.resistance_ohms
                    <= requirement.maximum_ohms
                ):
                    failures.append(
                        f"{requirement.reference} is {resistor.resistance_ohms:g}Ω, outside "
                        f"{requirement.minimum_ohms:g}–{requirement.maximum_ohms:g}Ω"
                    )
                path_details.append(
                    f"{resistor.reference}={resistor.resistance_ohms:g}Ω "
                    f"({requirement.first_net}/{requirement.second_net})"
                )
            for array in endpoint.resistor_arrays:
                failures.extend(
                    resistor_array_component_issues(
                        array_evidence,
                        reference=array.reference,
                        expected_symbol=array.expected_symbol,
                        expected_footprint=array.expected_footprint,
                        expected_value=array.expected_value,
                        expected_part_id=array.expected_part_id,
                        channel_pins=tuple(
                            (channel.first_pin, channel.second_pin) for channel in array.channels
                        ),
                        unmapped_pin_reasons=array.unmapped_pin_reasons,
                        component_kind="mapped CAN termination channel",
                    )
                )
                for channel in array.channels:
                    channel_issue = resistor_array_channel_issue(
                        array_evidence,
                        reference=array.reference,
                        channel_id=channel.id,
                        pin_a=channel.first_pin,
                        pin_b=channel.second_pin,
                        net_a=channel.first_net,
                        net_b=channel.second_net,
                    )
                    if channel_issue is not None:
                        failures.append(channel_issue)
                    path_details.append(
                        f"{array.reference}.{channel.id} maps "
                        f"{channel.first_net}/{channel.second_net}"
                    )
            array_limit = (
                " Internal array-channel resistance is not measured by the native netlist."
                if endpoint.resistor_arrays
                else ""
            )
            results.append(
                ElectricalCheck(
                    id=base_id,
                    status="FAIL" if failures else "PASS",
                    observed=observed_total
                    if not endpoint.resistor_arrays and len(path_details) == len(endpoint.resistors)
                    else None,
                    unit="Ω",
                    detail=(
                        f"{endpoint.topology} termination at {endpoint.id} on "
                        f"{bus.high_net}/{bus.low_net}: "
                        + ("; ".join(failures) if failures else ", ".join(path_details))
                        + "."
                        + array_limit
                    ),
                )
            )
            if endpoint.midpoint_capacitor is not None:
                assert endpoint.midpoint_net is not None
                results.append(
                    split_termination_capacitor_check(
                        endpoint.midpoint_capacitor,
                        endpoint.midpoint_net,
                        observed,
                        f"{base_id}/midpoint-capacitor",
                    )
                )
    return tuple(results)
