"""Check opt-in connector supply and return assignments against native evidence."""

from collections.abc import Mapping
from typing import TypedDict

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorInterfaceReview,
    ConnectorMappedPinEvidence,
)
from .connector_identity import connector_candidate_references
from .connector_power_role_separation import (
    common_power_domain_issues,
    common_power_role_issues,
    separate_power_domain_issues,
    separate_power_role_issues,
)
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    connected_pin_net_index,
    netlist_pin_net_assignments,
)


def connector_power_role_issues(pins: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    """Require one assigned net for each reviewed supply or return contact."""
    return tuple(
        f"{pin.component_pin} mapped {pin.role} requires one native net assignment; "
        f"observed {', '.join(pin.nets) or 'unassigned'}"
        for pin in pins
        if pin.role in {"supply", "return"} and len(pin.nets) != 1
    )


def connector_external_power_peer_issues(
    pins: tuple[ConnectorMappedPinEvidence, ...],
    observed: NetlistContract,
    required_components: Mapping[str, tuple[str, ...]],
    required_pins: Mapping[str, tuple[str, ...]],
    *,
    require_all_pins: bool = False,
    require_named_roles: bool = False,
    connector_references: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Require a fitted non-connector-component peer on each mapped power net."""
    assignments = connected_pin_net_index(observed)
    occurrences = netlist_pin_net_assignments(observed)
    ambiguous = ambiguous_native_pin_spellings(observed)
    no_connect = {
        pin.casefold()
        for pin, electrical_type in observed.pin_electrical_types.items()
        if electrical_type.casefold() == "no_connect"
    }
    connectors = {
        ref.casefold() for ref in connector_candidate_references(observed, connector_references)
    }
    dnp = {reference.casefold() for reference in observed.dnp_components}
    components = casefolded_unique_index({ref: ref for ref in observed.components})
    symbol_refs = casefolded_unique_index({ref: ref for ref in observed.component_symbols})
    inventory_refs = casefolded_unique_index({ref: ref for ref in observed.component_pin_numbers})
    declared_symbol_refs = {ref.casefold() for ref in observed.component_symbols}
    symbols = casefolded_unique_index(observed.component_symbols)
    inventories = casefolded_unique_index(observed.component_pin_numbers)

    fitted_peers: dict[str, set[str]] = {}
    fitted_pins: dict[str, set[str]] = {}
    for other, nets in assignments.items():
        reference, _, number = other.rpartition(".")
        inventory = inventories.get(reference, ())
        numbers = {pin.casefold() for pin in inventory}
        if (
            len(nets) == 1
            and len(occurrences.get(other, ())) == 1
            and other not in ambiguous
            and other not in no_connect
            and reference in components
            and components[reference] == inventory_refs.get(reference)
            and (
                reference not in declared_symbol_refs
                or components[reference] == symbol_refs.get(reference)
            )
            and not symbols.get(reference, "").casefold().startswith("power:")
            and len(numbers) == len(inventory)
            and number in numbers
            and reference not in dnp
            and reference not in connectors
            and not reference.startswith("#")
        ):
            net = next(iter(nets))
            fitted_peers.setdefault(net, set()).add(reference)
            fitted_pins.setdefault(net, set()).add(other)
    required = {
        number.casefold(): {ref.casefold() for ref in refs}
        for number, refs in required_components.items()
    }
    exact = {
        number.casefold(): {target.casefold() for target in targets}
        for number, targets in required_pins.items()
    }
    issues: list[str] = []
    for pin in pins:
        number = pin.component_pin.rpartition(".")[2].casefold()
        if pin.role not in {"supply", "return"}:
            if number in required or number in exact:
                issues.append(
                    f"{pin.component_pin} requires a mapped supply or return role for its power peer"
                )
            continue
        if require_named_roles and number not in required and number not in exact:
            issues.append(f"{pin.component_pin} mapped {pin.role} requires a named power peer")
            continue
        reference = pin.component_pin.rpartition(".")[0].casefold()
        nets = assignments.get(pin.component_pin.casefold(), frozenset())
        peers: set[str] = (
            fitted_peers.get(next(iter(nets)), set())
            if len(nets) == 1 and pin.component_pin.casefold() not in ambiguous
            else set()
        )
        connected: set[str] = (
            fitted_pins.get(next(iter(nets)), set())
            if len(nets) == 1 and pin.component_pin.casefold() not in ambiguous
            else set()
        )
        missing = exact.get(number, set()) - connected
        if number in exact and (
            bool(missing) if require_all_pins else not connected & exact[number]
        ):
            issues.append(
                f"{pin.component_pin} mapped {pin.role} has no fitted external component peer "
                f"pin from the reviewed set {', '.join(sorted(missing if require_all_pins else exact[number]))}"
            )
        elif number in required and not (peers - {reference}) & required[number]:
            issues.append(
                f"{pin.component_pin} mapped {pin.role} has no fitted external component peer "
                f"from the reviewed set {', '.join(sorted(required[number]))}"
            )
        elif not peers - {reference}:
            issues.append(
                f"{pin.component_pin} mapped {pin.role} has no unique fitted external "
                "component peer on its native net"
            )
    return tuple(issues)


def reviewed_power_contact_issues(
    review: ConnectorInterfaceReview | ConnectorCoverageEntry,
    pins: tuple[ConnectorMappedPinEvidence, ...],
    observed: NetlistContract,
    *,
    connector_references: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Apply only the power checks requested by the project."""
    power_checks = (
        review.require_connected_power_roles
        or review.require_external_power_peer
        or review.require_separate_power_roles
        or review.require_common_supply
        or review.require_common_return
        or review.require_common_power_domains
        or review.require_separate_power_domains
        or review.require_group_common_power_domains
        or review.require_group_separate_power_roles
    )
    if power_checks and review.reference.casefold() in {
        reference.casefold() for reference in observed.dnp_components
    }:
        return ("Requested connector power checks require a fitted connector",)
    if power_checks:
        invalid = tuple(
            f"{pin.component_pin} mapped {pin.role} has native no-connect electrical type"
            for pin in pins
            if pin.role in {"supply", "return"} and pin.electrical_type == "no_connect"
        )
        if invalid:
            return invalid
    if (
        review.require_connected_power_roles
        or review.require_external_power_peer
        or review.require_separate_power_roles
    ) and not any(pin.role in {"supply", "return"} for pin in pins):
        return (
            "Requested connector power checks require at least one mapped supply or return role",
        )
    return (
        *(common_power_domain_issues(pins) if review.require_common_power_domains else ()),
        *(separate_power_domain_issues(pins) if review.require_separate_power_domains else ()),
        *common_power_role_issues(
            pins, supply=review.require_common_supply, return_=review.require_common_return
        ),
        *(separate_power_role_issues(pins) if review.require_separate_power_roles else ()),
        *(connector_power_role_issues(pins) if review.require_connected_power_roles else ()),
        *(
            connector_external_power_peer_issues(
                pins,
                observed,
                review.required_power_peer_components,
                review.required_power_peer_pins,
                require_all_pins=review.require_all_power_peer_pins,
                require_named_roles=review.require_named_power_peer_roles,
                connector_references=connector_references,
            )
            if review.require_external_power_peer
            else ()
        ),
    )


class PowerDomainPolicyFields(TypedDict):
    require_connected_power_roles: bool
    require_external_power_peer: bool
    require_separate_power_roles: bool
    require_common_supply: bool
    require_common_return: bool
    require_common_power_domains: bool
    require_separate_power_domains: bool
    require_group_common_power_domains: bool
    require_group_separate_power_roles: bool
    power_domain_comparison_group: str | None
    power_domain_comparison_basis: str | None
    power_domain_group_members: tuple[str, ...]


def common_power_policy(review: ConnectorInterfaceReview) -> PowerDomainPolicyFields:
    """Retain common-role policy in the coverage entry."""
    return {
        "require_connected_power_roles": review.require_connected_power_roles,
        "require_external_power_peer": review.require_external_power_peer,
        "require_separate_power_roles": review.require_separate_power_roles,
        "require_common_supply": review.require_common_supply,
        "require_common_return": review.require_common_return,
        "require_common_power_domains": review.require_common_power_domains,
        "require_separate_power_domains": review.require_separate_power_domains,
        "require_group_common_power_domains": review.require_group_common_power_domains,
        "require_group_separate_power_roles": review.require_group_separate_power_roles,
        "power_domain_comparison_group": review.power_domain_comparison_group,
        "power_domain_comparison_basis": review.power_domain_comparison_basis,
        "power_domain_group_members": review.power_domain_group_members,
    }
