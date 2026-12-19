"""Check authored pin relationships against native netlist evidence."""

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_assignments,
)
from .pin_allowed_peers import unexpected_allowed_peers
from .pin_complete_inventory import incomplete_symbol_pins
from .pin_connectivity_models import PinConnectivityAnalysis
from .pin_exact_net_members import exact_net_member_issues
from .pin_forbidden_peers import forbidden_peer_issues
from .pin_net_cardinality import pin_net_cardinality_issues
from .pin_peer_fanout import (
    excessive_external_pins,
    excessive_external_references,
    insufficient_external_pins,
    uncertain_external_references,
)
from .pin_peer_inventory import incomplete_peer_pins
from .pin_relationship_functions import (
    component_footprint_issues,
    component_part_id_issues,
    component_symbol_issues,
    pin_electrical_type_issues,
    pin_function_issues,
)
from .pin_relationship_peers import (
    fitted_peer_net_index,
    insufficient_pin_peers,
    missing_required_peer_pins,
)
from .pin_review_inventory import reviewed_pin_inventory_checks


def pin_relationship_checks(
    spec: PinConnectivityAnalysis, observed: NetlistContract
) -> tuple[ElectricalCheck, ...]:
    """Check approved pin relationships against exact exported schematic nets."""
    open_pins = native_open_pins(observed)
    pin_nets: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin.casefold(), set()).add(net)
    components = casefolded_unique_index(observed.components)
    unique_inventories = casefolded_unique_index(observed.component_pin_numbers)
    inventories = {
        reference: {number.casefold() for number in numbers}
        for reference, numbers in unique_inventories.items()
        if len({number.casefold() for number in numbers}) == len(numbers)
    }
    occurrences = netlist_pin_net_assignments(observed)
    no_connect = {
        pin.casefold()
        for pin, kind in observed.pin_electrical_types.items()
        if kind.strip().casefold() == "no_connect"
    }
    ambiguous_pins = ambiguous_native_pin_spellings(observed) | {
        pin for pin, nets in occurrences.items() if len(nets) != 1
    }
    ambiguous_inventories = {
        ref.casefold() for ref in observed.component_pin_numbers
    } - inventories.keys()
    dnp = {reference.casefold() for reference in observed.dnp_components}
    peer_index = (
        fitted_peer_net_index(observed)
        if any(
            rule.minimum_peer_components is not None
            or rule.required_peer_pins
            or rule.maximum_external_references is not None
            or rule.maximum_external_pins is not None
            or rule.allowed_peer_pins
            or rule.minimum_external_pins is not None
            for rule in spec.rules
        )
        else {}
    )
    results: list[ElectricalCheck] = list(
        reviewed_pin_inventory_checks(spec.reviewed_pin_inventories, observed)
    )
    for rule in spec.rules:
        incomplete = (
            incomplete_symbol_pins(
                observed,
                (
                    *rule.pins,
                    *rule.required_peer_pins,
                    *rule.forbidden_peer_pins,
                    *rule.allowed_peer_pins,
                    *rule.peer_pins,
                    *rule.exact_net_members,
                ),
            )
            if rule.require_complete_symbol_inventory or rule.topology == "unconnected"
            else ()
        )
        actual = {pin: tuple(sorted(pin_nets.get(pin.casefold(), ()))) for pin in rule.pins}
        single = {pin: nets[0] for pin, nets in actual.items() if len(nets) == 1}
        incomplete_peers = (
            incomplete_peer_pins(observed, single, rule.pins)
            if rule.require_complete_peer_inventories
            else ()
        )
        unknown = sorted(
            pin for pin in rule.pins if pin.rsplit(".", 1)[0].casefold() not in components
        )
        unknown_pins = sorted(
            pin
            for pin in rule.pins
            if (inventory := inventories.get(pin.rsplit(".", 1)[0].casefold())) is not None
            and pin.rsplit(".", 1)[1].casefold() not in inventory
        )
        missing_pin_inventory = sorted(
            {
                pin.rsplit(".", 1)[0]
                for pin in rule.pins
                if rule.topology in {"assigned", "unconnected"}
                and (rule.topology == "unconnected" or not actual[pin])
                and pin.rsplit(".", 1)[0].casefold() in components
                and pin.rsplit(".", 1)[0].casefold() not in inventories
            }
        )
        ambiguous = sorted(
            pin
            for pin in rule.pins
            if pin.casefold() in ambiguous_pins
            or pin.rpartition(".")[0].casefold() in ambiguous_inventories
        )
        dnp_pins = (
            sorted(pin for pin in rule.pins if pin.rsplit(".", 1)[0].casefold() in dnp)
            if rule.topology != "unconnected" or rule.require_fitted_components
            else []
        )
        no_connect_pins = sorted(
            pin for pin in rule.pins if pin.casefold() in no_connect and actual[pin]
        )
        conflicting_open = sorted(
            pin for pin in rule.pins if pin.casefold() in open_pins and actual[pin]
        )
        connected = (
            len(single) == len(rule.pins)
            and not unknown
            and not unknown_pins
            and not ambiguous
            and not dnp_pins
            and not conflicting_open
            and not no_connect_pins
        )
        peer_issues = insufficient_pin_peers(
            observed,
            single,
            rule.pins,
            rule.minimum_peer_components,
            rule.peer_references,
            rule.peer_pins,
            index=peer_index,
        )
        missing_peers = missing_required_peer_pins(peer_index, single, rule.required_peer_pins)
        forbidden_peers = forbidden_peer_issues(observed, single, rule.forbidden_peer_pins)
        exact_members = exact_net_member_issues(observed, single, rule.exact_net_members)
        unexpected_peers = unexpected_allowed_peers(
            peer_index, single, rule.pins, rule.allowed_peer_pins
        )
        function_issues = pin_function_issues(observed, rule.expected_pin_functions)
        type_issues = pin_electrical_type_issues(observed, rule.expected_pin_electrical_types)
        symbol_issues = component_symbol_issues(observed, rule.expected_component_symbols)
        footprint_issues = component_footprint_issues(observed, rule.expected_component_footprints)
        part_id_issues = component_part_id_issues(observed, rule.expected_component_part_ids)
        cardinality_issues = pin_net_cardinality_issues(
            single, rule.minimum_distinct_nets, rule.maximum_distinct_nets
        )
        excessive_fanout = excessive_external_references(
            peer_index, single, rule.pins, rule.maximum_external_references
        )
        excessive_pin_fanout = excessive_external_pins(
            peer_index, single, rule.pins, rule.maximum_external_pins
        )
        insufficient_pins = insufficient_external_pins(
            peer_index, single, rule.pins, rule.minimum_external_pins
        )
        uncertain_fanout = (
            uncertain_external_references(observed, single, rule.pins)
            if rule.maximum_external_references is not None
            or rule.maximum_external_pins is not None
            or rule.minimum_external_pins is not None
            or rule.allowed_peer_pins
            else ()
        )
        permitted = not any(
            net in rule.forbidden_nets or (bool(rule.allowed_nets) and net not in rule.allowed_nets)
            for net in single.values()
        )
        if rule.topology == "common_net":
            passed = (
                connected
                and permitted
                and not peer_issues
                and not missing_peers
                and not forbidden_peers
                and not excessive_fanout
                and not uncertain_fanout
                and len(set(single.values())) == 1
                and (rule.net is None or next(iter(single.values())) == rule.net)
            )
            requirement = f"one net{f' named {rule.net}' if rule.net else ''}"
        elif rule.topology == "separate_nets":
            passed = connected and len(set(single.values())) == len(rule.pins)
            requirement = "a distinct net for each pin"
        elif rule.topology == "assigned":
            passed = (
                connected
                and not missing_pin_inventory
                and permitted
                and not peer_issues
                and not forbidden_peers
                and not excessive_fanout
                and not uncertain_fanout
            )
            requirement = "exactly one assigned net for each pin"
        else:
            passed = (
                not unknown
                and not unknown_pins
                and not ambiguous
                and not dnp_pins
                and not missing_pin_inventory
                and all(not nets for nets in actual.values())
            )
            requirement = "no net assignment (intentionally unused)"
        passed = (
            passed
            and not incomplete
            and not incomplete_peers
            and not function_issues
            and not type_issues
            and not symbol_issues
            and not footprint_issues
            and not part_id_issues
            and not excessive_pin_fanout
            and not unexpected_peers
            and not insufficient_pins
            and not cardinality_issues
            and not exact_members
        )
        if rule.forbidden_nets:
            requirement += f" outside {sorted(rule.forbidden_nets)}"
        if rule.allowed_nets:
            requirement += f" within {sorted(rule.allowed_nets)}"
        if rule.minimum_peer_components is not None:
            requirement += (
                f" with at least {rule.minimum_peer_components} external fitted components"
            )
        if rule.maximum_external_references is not None:
            requirement += (
                f" with at most {rule.maximum_external_references} external fitted references"
            )
        if rule.maximum_external_pins is not None:
            requirement += f" with at most {rule.maximum_external_pins} external fitted pins"
        if rule.minimum_external_pins is not None:
            requirement += f" with at least {rule.minimum_external_pins} external fitted pins"
        if rule.allowed_peer_pins:
            requirement += f" with external pins limited to {sorted(rule.allowed_peer_pins)}"
        if rule.required_peer_pins:
            requirement += f" reaching required pins {sorted(rule.required_peer_pins)}"
        if rule.forbidden_peer_pins:
            requirement += f" isolated from pins {sorted(rule.forbidden_peer_pins)}"
        if rule.peer_pins:
            requirement += f" through {sorted(rule.peer_pins)}"
        if rule.peer_references:
            requirement += f" among {sorted(rule.peer_references)}"
        inventory_detail = (
            f"; missing symbol pin inventory={missing_pin_inventory}"
            if missing_pin_inventory
            else ""
        )
        if incomplete:
            inventory_detail += f"; incomplete native symbol inventories={incomplete}"
        if incomplete_peers:
            inventory_detail += f"; incomplete native peer inventories={incomplete_peers}"
        if no_connect_pins:
            inventory_detail += f"; no-connect pins with assignments={no_connect_pins}"
        if ambiguous:
            inventory_detail += f"; ambiguous native identities={ambiguous}"
        if missing_peers:
            inventory_detail += f"; missing required peer pins={missing_peers}"
        if forbidden_peers:
            inventory_detail += f"; forbidden peer issues={forbidden_peers}"
        if unexpected_peers:
            inventory_detail += f"; unexpected external peers={unexpected_peers}"
        if excessive_fanout:
            inventory_detail += f"; excessive external fanout={excessive_fanout}"
        if excessive_pin_fanout:
            inventory_detail += f"; excessive external pin fanout={excessive_pin_fanout}"
        if insufficient_pins:
            inventory_detail += f"; insufficient external pins={insufficient_pins}"
        if uncertain_fanout:
            inventory_detail += f"; uncertain external identities={uncertain_fanout}"
        if function_issues:
            inventory_detail += f"; pin function mismatches={function_issues}"
        if type_issues:
            inventory_detail += f"; pin electrical type mismatches={type_issues}"
        if footprint_issues:
            inventory_detail += f"; component footprint mismatches={footprint_issues}"
        if part_id_issues:
            inventory_detail += f"; component part ID mismatches={part_id_issues}"
        if cardinality_issues:
            inventory_detail += f"; distinct net count mismatch={cardinality_issues}"
        if exact_members:
            inventory_detail += f"; exact net membership mismatch={exact_members}"
        if symbol_issues:
            inventory_detail += f"; component symbol mismatches={symbol_issues}"
        if peer_issues:
            inventory_detail += f"; insufficient peers={peer_issues}"
        excluded = sorted(pin for pin, net in single.items() if net in rule.forbidden_nets)
        if excluded:
            inventory_detail += f"; forbidden net assignments={excluded}"
        outside = sorted(
            pin for pin, net in single.items() if rule.allowed_nets and net not in rule.allowed_nets
        )
        if outside:
            inventory_detail += f"; assignments outside allowed nets={outside}"
        results.append(
            ElectricalCheck(
                id=f"pin-connectivity/{rule.id}",
                status="PASS" if passed else "FAIL",
                detail=(
                    f"All {len(rule.pins)} reviewed pins have {requirement}."
                    if passed
                    else f"Expected {requirement}; observed={actual}; unknown components={unknown}; "
                    f"unknown symbol pins={unknown_pins}; DNP pins={dnp_pins}; "
                    f"conflicting open pins={conflicting_open}{inventory_detail}."
                ),
            )
        )
    return tuple(results)
