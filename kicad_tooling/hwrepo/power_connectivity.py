"""Authored power-source/load membership checks against a native netlist."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .native_exact_pin_evidence import exact_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_inventory_contains,
    netlist_pin_net_assignments,
)
from .power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from .power_pin_signatures import PowerPinSignatureIndex


def power_connectivity_checks(
    spec: PowerConnectivityAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Compare reviewed source and load pin assignments with the KiCad netlist."""
    endpoint_issues = power_endpoint_issue_checker(observed)

    def source_group_issues(
        group: PowerSourceGroupRequirement, expected_net: str
    ) -> tuple[list[str], list[str]]:
        endpoint_results = [
            (endpoint, endpoint_issues(endpoint, expected_net)) for endpoint in group.endpoints
        ]
        matching = [endpoint.reference for endpoint, issues in endpoint_results if not issues]
        if group.selection == "all":
            issues = [
                f"{endpoint.reference}: {'; '.join(found)}"
                for endpoint, found in endpoint_results
                if found
            ]
            return issues, matching
        if matching:
            return [], matching
        return [
            f"{endpoint.reference}: {'; '.join(found)}" for endpoint, found in endpoint_results
        ], matching

    results: list[ElectricalCheck] = []
    for rail in spec.rails:
        for group in rail.source_groups:
            failures, matching = source_group_issues(group, rail.net)
            results.append(
                ElectricalCheck(
                    id=f"power-connectivity/{rail.id}/source/{group.id}",
                    status="FAIL" if failures else "PASS",
                    detail=(
                        "; ".join(failures)
                        if failures
                        else (
                            f"All declared source endpoints match net {rail.net}."
                            if group.selection == "all"
                            else f"At least one declared alternative source endpoint matches net {rail.net}: {', '.join(matching)}."
                        )
                    ),
                )
            )
        for load in rail.loads:
            failures = [
                f"{endpoint.reference}: {'; '.join(issues)}"
                for endpoint in load.endpoints
                if (issues := endpoint_issues(endpoint, rail.net))
            ]
            results.append(
                ElectricalCheck(
                    id=f"power-connectivity/{rail.id}/load/{load.id}",
                    status="FAIL" if failures else "PASS",
                    detail=(
                        "; ".join(failures)
                        if failures
                        else f"All declared load endpoints match net {rail.net}."
                    ),
                )
            )
    return tuple(results)


def power_endpoint_issue_checker(
    observed: NetlistContract,
) -> Callable[[PowerPinEndpointRequirement, str], list[str]]:
    """Build a shared native identity and pin assignment checker."""
    signatures = PowerPinSignatureIndex(observed)
    pin_nets = netlist_pin_net_assignments(observed)
    exact_assignments = exact_pin_assignments(observed)
    net_counts = Counter(net.casefold() for net in observed.nets)
    open_pins = native_open_pins(observed)
    ambiguous = ambiguous_native_pin_spellings(observed)
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    components = casefolded_unique_index(
        {reference: (reference, component) for reference, component in observed.components.items()}
    )
    symbols = casefolded_unique_index(observed.component_symbols)
    dnp = {reference.casefold() for reference in observed.dnp_components}

    def endpoint_issues(endpoint: PowerPinEndpointRequirement, expected_net: str) -> list[str]:
        if net_counts[expected_net.casefold()] > 1:
            return [f"Native net name {expected_net} is ambiguous"]
        key = endpoint.reference.casefold()
        component_entry = components.get(key)
        if component_entry is None:
            return [f"{endpoint.reference} is absent or ambiguous in the netlist"]
        actual_reference, component = component_entry
        issues: list[str] = []
        if key in dnp:
            issues.append(f"{actual_reference} is marked DNP")
        if symbols.get(key) != endpoint.symbol:
            issues.append(
                f"{actual_reference} symbol is {symbols.get(key) or 'unknown'}; "
                f"expected {endpoint.symbol}"
            )
        if component.footprint != endpoint.footprint:
            issues.append(
                f"{actual_reference} footprint is {component.footprint or 'empty'}; "
                f"expected {endpoint.footprint}"
            )
        for signature in endpoint.pin_signatures:
            issues.extend(
                signatures.issues(
                    signature.pin,
                    signature.function,
                    signature.electrical_type,
                    endpoint=True,
                )
            )
        for pin in endpoint.pins:
            pin_key = pin.casefold()
            if pin_key in ambiguous or len(pin_nets.get(pin_key, ())) > 1:
                issues.append(f"{pin} has repeated or ambiguous native assignments")
                continue
            electrical_type = electrical_types.get(pin_key)
            if electrical_type is not None and electrical_type.casefold() == "no_connect":
                issues.append(f"{pin} native electrical type is no_connect")
                continue
            if pin_key in open_pins:
                issues.append(f"{pin} is explicitly unconnected in native evidence")
                continue
            inventory_match = netlist_pin_inventory_contains(observed, pin)
            if inventory_match is None:
                issues.append(f"{pin} native symbol pin inventory is unavailable or ambiguous")
                continue
            if not inventory_match:
                issues.append(f"{pin} is absent from the native symbol pin inventory")
                continue
            actual_nets = set(pin_nets.get(pin_key, ()))
            exact_net = exact_assignments.get(native_pin_key(pin))
            if actual_nets != {expected_net} or exact_net != expected_net:
                assigned = ", ".join(sorted(actual_nets)) if actual_nets else "unconnected"
                issues.append(f"{pin} is assigned to {assigned}; expected {expected_net}")
        return issues

    return endpoint_issues
