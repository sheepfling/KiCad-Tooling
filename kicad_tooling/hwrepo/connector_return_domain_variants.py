"""Review return pins on different connector identities assigned to separate nets."""

from __future__ import annotations

from collections import Counter

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_identity import connector_candidate_references, is_return_function
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index
from .return_net_models import ReturnNetGroup
from .return_nets import return_net_groups


def connector_return_domain_variants(
    observed: NetlistContract,
    reviewed_connector_references: tuple[str, ...] = (),
) -> tuple[ReturnNetGroup, ...]:
    """Find distinct assigned return nets across connectors with different identities.

    This is a low-confidence review cue for cases that neither share an exact
    connector identity nor use indexed return labels. It does not imply that
    the observed domains should be joined.
    """
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, reviewed_connector_references)
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    pin_numbers = casefolded_unique_index(observed.component_pin_numbers)
    functions = casefolded_unique_index(
        {pin: (pin, function) for pin, function in observed.pin_functions.items()}
    )
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)

    assignments_by_pin = connected_pin_net_index(observed)

    indexed_return_names = {
        name.casefold() for group in return_net_groups(observed) for name in group.nets
    }
    assignments: list[tuple[str, tuple[str, str], str, str]] = []

    for pin_key, (pin, function) in functions.items():
        reference, separator, pin_number = pin.rpartition(".")
        reference_key = reference.casefold()
        component = components.get(reference_key)
        symbol = symbols.get(reference_key)
        inventory = pin_numbers.get(reference_key)
        electrical_type = electrical_types.get(pin_key)
        pin_assignments = tuple(assignments_by_pin.get(pin_key, ()))
        if (
            not separator
            or reference_key not in connector_references
            or reference_key in dnp_references
            or component is None
            or symbol is None
            or inventory is None
            or pin_number not in inventory
            or not component.value.strip()
            or not component.footprint.strip()
            or not is_return_function(function)
            or electrical_type is None
            or electrical_type.strip().casefold() != "passive"
            or len(pin_assignments) != 1
        ):
            continue

        net_name = pin_assignments[0]
        if net_name.casefold() in indexed_return_names:
            continue
        assignments.append(
            (
                reference,
                (component.value.strip().casefold(), component.footprint.strip().casefold()),
                net_name,
                pin,
            )
        )

    # A connector has one identity, so distinct identities imply distinct
    # references. Count peers differing in both identity and net by inclusion
    # and exclusion, avoiding a pairwise scan on large connector inventories.
    identities = Counter(identity for _, identity, _, _ in assignments)
    nets = Counter(net for _, _, net, _ in assignments)
    combinations = Counter((identity, net) for _, identity, net, _ in assignments)
    participating = {
        item
        for item in assignments
        if len(assignments) - identities[item[1]] - nets[item[2]] + combinations[item[1], item[2]]
        > 0
    }
    if not participating:
        return ()

    pins_by_net: dict[str, set[str]] = {}
    for _, _, net_name, pin in participating:
        pins_by_net.setdefault(net_name, set()).add(pin)
    group = ReturnNetGroup(
        stem="connector return domains across different interface identities",
        nets={
            net_name: tuple(sorted(pins, key=lambda pin: (pin.casefold(), pin)))
            for net_name, pins in sorted(
                pins_by_net.items(), key=lambda item: (item[0].casefold(), item[0])
            )
        },
    )
    return (group,)
