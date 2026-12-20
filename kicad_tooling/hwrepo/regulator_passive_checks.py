"""Compare authored regulator-passive topology with native netlist evidence."""

from __future__ import annotations

from .capacitance_values import parse_capacitance_pf
from .casefold_mapping_lookup import lookup_unique_casefold
from .native_exact_pin_evidence import exact_pin_assignments
from .native_pin_identity import is_native_pin_reference, native_pin_key
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins
from .regulator_capacitor_envelope import regulator_capacitor_envelope_issues
from .regulator_passive_models import (
    RegulatorPassiveComponentRequirement,
    RegulatorPassiveTopologyMap,
)


def _component_issues(
    requirement: RegulatorPassiveComponentRequirement,
    observed: NetlistContract,
) -> tuple[str, ...]:
    issues: list[str] = []
    component = lookup_unique_casefold(observed.components, requirement.reference)
    symbol = lookup_unique_casefold(observed.component_symbols, requirement.reference)
    if component is None:
        issues.append(f"{requirement.reference} is absent or ambiguous in the native netlist")
    else:
        if component.value != requirement.value:
            issues.append(
                f"{requirement.reference} value is {component.value!r}; expected {requirement.value!r}"
            )
        if component.footprint != requirement.footprint:
            issues.append(
                f"{requirement.reference} footprint is {component.footprint or '<empty>'}; "
                f"expected {requirement.footprint!r}"
            )
        if requirement.part_id is not None and (
            component.part_id is None
            or component.part_id.casefold() != requirement.part_id.casefold()
        ):
            issues.append(
                f"{requirement.reference} PART_ID is {component.part_id or '<missing>'}; "
                f"expected {requirement.part_id!r}"
            )
    if symbol != requirement.symbol:
        issues.append(
            f"{requirement.reference} symbol is {symbol or '<unknown>'}; "
            f"expected {requirement.symbol!r}"
        )
    if requirement.reference.casefold() in {item.casefold() for item in observed.dnp_components}:
        issues.append(f"{requirement.reference} is marked DNP but the map requires it fitted")

    actual_pins = lookup_unique_casefold(observed.component_pin_numbers, requirement.reference)
    expected_numbers = {native_pin_key(item.pin)[1] for item in requirement.pins}
    if actual_pins is None:
        issues.append(f"{requirement.reference} native pin inventory is unavailable or ambiguous")
    elif set(actual_pins) != expected_numbers or len(actual_pins) != len(expected_numbers):
        issues.append(
            f"{requirement.reference} native pin inventory differs from the complete authored map"
        )

    open_pins = native_open_pins(observed)
    assignments = exact_pin_assignments(observed)
    for pin_requirement in requirement.pins:
        if pin_requirement.net is not None and pin_requirement.pin.casefold() in open_pins:
            issues.append(f"{pin_requirement.pin} is explicitly unconnected in native evidence")
        actual_net = assignments.get(native_pin_key(pin_requirement.pin))
        actual_nets = (actual_net,) if actual_net is not None else ()
        if pin_requirement.net is None:
            actual_nets = tuple(
                net
                for net, pins in observed.nets.items()
                if any(
                    native_pin_key(pin) == native_pin_key(pin_requirement.pin)
                    for pin in pins
                    if is_native_pin_reference(pin)
                )
            )
        expected_nets = () if pin_requirement.net is None else (pin_requirement.net,)
        if actual_nets != expected_nets:
            actual = ", ".join(actual_nets) if actual_nets else "unconnected"
            issues.append(
                f"{pin_requirement.pin} is assigned to {actual}; expected "
                f"{pin_requirement.net if pin_requirement.net is not None else 'unconnected'!r}"
            )
    return tuple(issues)


def regulator_passive_topology_issues(
    requirements: RegulatorPassiveTopologyMap,
    observed: NetlistContract,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Return deterministic topology issues for each authored regulator entry."""
    results: list[tuple[str, tuple[str, ...]]] = []
    for item in requirements.requirements:
        regulator_issues = _component_issues(item.regulator, observed)
        variants = ((item.id, item.required_passives),) + tuple(
            (alternative.id, alternative.required_passives)
            for alternative in item.approved_alternatives
        )
        all_variant_references = {
            passive.component.reference.casefold()
            for _, passives in variants
            for passive in passives
        }
        dnp_references = {reference.casefold() for reference in observed.dnp_components}
        if regulator_issues:
            results.append((item.id, regulator_issues))
            continue
        variant_issues: list[str] = []
        matched_variant = False
        for variant_id, passives in variants:
            selected_references = {passive.component.reference.casefold() for passive in passives}
            variant_issue_set = {
                f"{passive.role}: {message}"
                for passive in passives
                for message in _component_issues(passive.component, observed)
            }
            for passive in passives:
                if passive.capacitor_envelope is not None:
                    nominal = parse_capacitance_pf(passive.component.value)
                    if nominal is None:
                        variant_issue_set.add(f"{passive.role}: unsupported capacitor value")
                    else:
                        variant_issue_set.update(
                            regulator_capacitor_envelope_issues(
                                passive.capacitor_envelope, nominal, passive.component.reference
                            )
                        )
            for reference in all_variant_references - selected_references:
                if (
                    reference not in dnp_references
                    and lookup_unique_casefold(observed.components, reference) is not None
                ):
                    variant_issue_set.add(f"unselected variant component {reference} is fitted")
            issues = tuple(sorted(variant_issue_set))
            if not issues:
                matched_variant = True
                break
            variant_issues.extend(f"approved variant {variant_id!r}: {issue}" for issue in issues)
        if not matched_variant:
            results.append((item.id, tuple(sorted(set(variant_issues)))))
    return tuple(results)
