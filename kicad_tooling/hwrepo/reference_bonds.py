"""Validate exact source-mapped two-pin reference-bond components."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index, lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index, netlist_pin_nets_sorted
from .reference_bond_models import ReferenceBondRequirement


def reference_bond_issues(
    observed: NetlistContract, requirement: ReferenceBondRequirement
) -> tuple[str, ...]:
    """Compare one reviewed passive bond and its exact pins, value, and nets."""
    issues: list[str] = []
    reference = requirement.reference
    component = lookup_unique_casefold(observed.components, reference)
    if component is None:
        return (f"{reference} is absent or ambiguous in the native netlist",)
    if component.value != requirement.expected_value:
        issues.append(
            f"{reference} value is {component.value or '<empty>'}; expected {requirement.expected_value}"
        )
    if component.footprint != requirement.expected_footprint:
        issues.append(
            f"{reference} footprint is {component.footprint or '<empty>'}; "
            f"expected {requirement.expected_footprint}"
        )
    symbol = lookup_unique_casefold(observed.component_symbols, reference)
    if symbol != requirement.expected_symbol:
        issues.append(
            f"{reference} symbol is {symbol or '<unknown>'}; expected {requirement.expected_symbol}"
        )
    if reference.casefold() in {item.casefold() for item in observed.dnp_components}:
        issues.append(f"{reference} is marked DNP but the mapped reference bond requires it fitted")

    expected_pins = {requirement.side_a_pin.casefold(), requirement.side_b_pin.casefold()}
    inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
    if inventory is None:
        issues.append(f"{reference} native pin inventory is unavailable")
    else:
        actual_pins = {f"{reference}.{number}".casefold() for number in inventory}
        if actual_pins != expected_pins or len(inventory) != 2:
            issues.append(
                f"{reference} native pin inventory does not match the mapped two-pin bond"
            )

    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    pin_net_index = netlist_pin_net_index(observed)
    for pin in (requirement.side_a_pin, requirement.side_b_pin):
        if (electrical_types.get(pin.casefold()) or "").casefold() != "passive":
            issues.append(f"{pin} is not exported as a passive bond pin")
    expected_assignments = (
        (requirement.side_a_pin, requirement.side_a_net),
        (requirement.side_b_pin, requirement.side_b_net),
    )
    for pin, expected_net in expected_assignments:
        assigned_nets = netlist_pin_nets_sorted(pin_net_index, pin)
        if assigned_nets != (expected_net,):
            issues.append(
                f"{pin} is on {', '.join(assigned_nets) or 'unconnected'}; expected {expected_net}"
            )
    return tuple(issues)
