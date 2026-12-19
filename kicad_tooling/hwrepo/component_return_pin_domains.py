"""Review fitted components whose recognized return pins span nets."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import connector_candidate_references, is_return_function
from .design_lint_component_return_candidate_evidence import (
    ComponentReturnPinCandidate,
    ComponentReturnPinFindingEvidence,
    ComponentReturnPinObservation,
    component_return_pin_candidate,
)
from .design_lint_rule_types import DesignLintRuleId
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_index

RULE_ID: DesignLintRuleId = "component.repeated_return_pin_function"


def component_return_pin_net_divergences(
    observed: NetlistContract,
    declared_connector_references: tuple[str, ...] = (),
) -> tuple[ComponentReturnPinCandidate, ...]:
    """Review a fitted non-connector with assigned return pins on distinct nets."""
    connectors = {
        reference.casefold()
        for reference in connector_candidate_references(observed, declared_connector_references)
    }
    component_references = {reference.casefold() for reference in observed.components}
    unpopulated = {reference.casefold() for reference in observed.dnp_components}
    symbols = casefolded_unique_index(observed.component_symbols)
    functions = casefolded_unique_index(observed.pin_functions)
    nets_by_pin = netlist_pin_net_index(observed)
    open_pins = native_open_pins(observed)
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)

    grouped: dict[str, list[tuple[str, str, tuple[str, ...]]]] = {}
    for pin, function in observed.pin_functions.items():
        if (
            "." not in pin
            or functions.get(pin.casefold()) != function
            or not is_return_function(function)
        ):
            continue
        reference = pin.rsplit(".", 1)[0]
        reference_key = reference.casefold()
        if (
            reference_key not in component_references
            or reference_key in connectors
            or reference_key in unpopulated
            or reference_key not in symbols
        ):
            continue
        if pin.casefold() in open_pins:
            continue
        assignments = tuple(sorted(nets_by_pin.get(pin.casefold(), ()), key=str.casefold))
        if len(assignments) != 1 or reliable.get(pin.casefold()) != assignments[0]:
            continue
        grouped.setdefault(reference_key, []).append((pin, function, assignments))

    candidates: list[ComponentReturnPinCandidate] = []
    for entries in grouped.values():
        if len(entries) < 2:
            continue
        if len({assignments[0] for _, _, assignments in entries}) < 2:
            continue
        entries.sort(key=lambda item: (item[0].casefold(), item[0]))
        reference = entries[0][0].rsplit(".", 1)[0]
        symbol = symbols[reference.casefold()]
        source = ComponentReturnPinFindingEvidence(
            observed=observed,
            declared_connector_references=declared_connector_references,
            reference=reference,
            symbol=symbol,
            pins=tuple(
                ComponentReturnPinObservation(pin, function, assignments)
                for pin, function, assignments in entries
            ),
        )
        candidates.append(component_return_pin_candidate(source))
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
