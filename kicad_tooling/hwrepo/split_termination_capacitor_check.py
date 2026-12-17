"""Verify a reviewed split-termination capacitor against native evidence."""

from .capacitance_values import parse_capacitance_pf
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins
from .split_termination_capacitor_models import SplitTerminationCapacitorRequirement


def split_termination_capacitor_check(
    requirement: SplitTerminationCapacitorRequirement,
    midpoint_net: str,
    observed: NetlistContract,
    check_id: str,
) -> ElectricalCheck:
    """Check one explicitly mapped capacitor and its exact two native pin nets."""
    issues: list[str] = []
    reference_key = requirement.reference.casefold()
    component_matches = [
        (reference, component)
        for reference, component in observed.components.items()
        if reference.casefold() == reference_key
    ]
    if len(component_matches) != 1:
        issues.append(
            f"{requirement.reference} is "
            + ("absent" if not component_matches else "ambiguous")
            + " in the native netlist"
        )
        component = None
    else:
        _, component = component_matches[0]

    symbols = [
        symbol
        for reference, symbol in observed.component_symbols.items()
        if reference.casefold() == reference_key
    ]
    if len(symbols) != 1 or symbols[0] != requirement.expected_symbol:
        actual = symbols[0] if len(symbols) == 1 else "<unknown>"
        issues.append(
            f"{requirement.reference} symbol is {actual}; expected {requirement.expected_symbol}"
        )

    if component is not None:
        if component.footprint != requirement.expected_footprint:
            issues.append(
                f"{requirement.reference} footprint is {component.footprint or '<empty>'}; "
                f"expected {requirement.expected_footprint}"
            )
        if reference_key in {item.casefold() for item in observed.dnp_components}:
            issues.append(f"{requirement.reference} is DNP but must be fitted")
        capacitance_pf = parse_capacitance_pf(component.value)
        if capacitance_pf is None:
            issues.append(f"{requirement.reference} has no recognized positive capacitance value")
        elif not (
            requirement.minimum_nominal_capacitance_pf
            <= capacitance_pf
            <= requirement.maximum_nominal_capacitance_pf
        ):
            issues.append(
                f"{requirement.reference} is {capacitance_pf:g}pF, outside "
                f"{requirement.minimum_nominal_capacitance_pf:g}–"
                f"{requirement.maximum_nominal_capacitance_pf:g}pF"
            )
    else:
        capacitance_pf = None

    inventory_matches = [
        numbers
        for reference, numbers in observed.component_pin_numbers.items()
        if reference.casefold() == reference_key
    ]
    expected_pins = {requirement.midpoint_pin.casefold(), requirement.reference_pin.casefold()}
    if len(inventory_matches) != 1:
        issues.append(
            f"{requirement.reference} native pin inventory is "
            + ("missing" if not inventory_matches else "ambiguous")
        )
    else:
        pin_numbers = {str(number).casefold() for number in inventory_matches[0]}
        expected_numbers = {
            requirement.midpoint_pin.rsplit(".", 1)[1].casefold(),
            requirement.reference_pin.rsplit(".", 1)[1].casefold(),
        }
        if len(pin_numbers) != 2 or pin_numbers != expected_numbers:
            issues.append(
                f"{requirement.reference} native pin inventory is "
                f"{', '.join(sorted(pin_numbers)) or '<empty>'}; expected exactly "
                f"{', '.join(sorted(expected_numbers))}"
            )

    native_pins = {
        pin.casefold()
        for pin in set(observed.pin_functions)
        | {pin for pins in observed.nets.values() for pin in pins}
        if pin.rsplit(".", 1)[0].casefold() == reference_key
    }
    extra_pins = native_pins - expected_pins
    if extra_pins:
        issues.append(
            f"{requirement.reference} has unexpected mapped pins: " + ", ".join(sorted(extra_pins))
        )

    pin_nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin.casefold(), set()).add(net)
    open_pins = native_open_pins(observed)
    for pin, expected_net in (
        (requirement.midpoint_pin, midpoint_net),
        (requirement.reference_pin, requirement.reference_net),
    ):
        assigned = pin_nets.get(pin.casefold(), set())
        if pin.casefold() in open_pins:
            issues.append(f"{pin} is explicitly reported unconnected by the native export")
        if assigned != {expected_net}:
            actual = ", ".join(sorted(assigned)) if assigned else "unconnected"
            issues.append(f"{pin} is assigned to {actual}; expected only {expected_net}")

    return ElectricalCheck(
        id=check_id,
        status="FAIL" if issues else "PASS",
        observed=None if capacitance_pf is None else float(capacitance_pf),
        unit="pF",
        detail=(
            "; ".join(issues)
            if issues
            else f"{requirement.reference}={capacitance_pf:g}pF maps "
            f"{requirement.midpoint_pin} to {midpoint_net} and "
            f"{requirement.reference_pin} to {requirement.reference_net}."
        ),
    )
