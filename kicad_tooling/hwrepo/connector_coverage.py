"""Source-bound coverage checks for project-authored connector/interface reviews."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal

from .connector_comparison_scope_types import (
    ConnectorComparisonScope,
    ConnectorComparisonScopes,
)
from .connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    ConnectorMappedPinEvidence,
    ConnectorMappedPinEvidenceByComponentPin,
)
from .connector_identity import connector_candidate_references
from .connector_inventory_states import connector_inventory_state_issues
from .connector_native_identity import connector_native_identity
from .connector_power_group_separation import (
    check_power_domain_groups,
    current_power_group_evidence,
)
from .connector_power_role_connectivity import common_power_policy, reviewed_power_contact_issues
from .connector_required_roles import unclassified_mapped_roles
from .connector_review_identity import (
    duplicate_connector_review_entry,
    duplicate_connector_review_references,
    unique_covered_connector_entries,
)
from .connector_reviewed_connectivity import reviewed_contact_assignment_issues
from .connector_reviewed_identity import reviewed_connector_identity_issues
from .connector_reviewed_pin_metadata import reviewed_pin_metadata_issues
from .connector_unavailable_entry import unavailable_connector_entry
from .connector_undeclared_entry import undeclared_connector_entry
from .connector_unreviewed_pins import (
    unreviewed_component_pin_evidence as collect_unreviewed_connector_pins,
)
from .interface_catalog_models import InterfacePin, InterfaceRecord
from .model_primitives import Reference, RepositoryPath
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pins,
    contradictory_native_pins,
)

_SCOPE = (
    "Symbol-backed references matching J, P, X, or CN followed by digits, plus symbols from "
    "standard Connector libraries except Connector:TestPoint symbols; this candidate scan does "
    "not prove that every physical interface was found. Exact project-reviewed interface "
    "references can extend connector-pin heuristics to custom symbols. A project-owned inventory "
    "review is required before connector coverage is complete."
)


def evaluate(
    observed: NetlistContract,
    project_interfaces: tuple[str, ...],
    reviews: tuple[ConnectorInterfaceReview, ...],
    interfaces: Mapping[str, InterfaceRecord] | None = None,
    interface_catalog_path: RepositoryPath | None = None,
    interface_catalog_sha256: str | None = None,
    catalog_issues: tuple[str, ...] = (),
    inventory_review: ConnectorInventoryReview | None = None,
) -> ConnectorCoverageReport:
    """Compare declared review coverage with exact interface and exported pin inventories."""
    nets_by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            nets_by_pin.setdefault(pin, set()).add(net)
    contradictory = contradictory_native_pins(observed)
    ambiguous = ambiguous_native_pins(observed)
    native_identity = connector_native_identity(observed)
    review_by_reference = {item.reference: item for item in reviews}
    duplicate_reviews = duplicate_connector_review_references(reviews)
    review_references = set(review_by_reference)
    candidates = set(
        connector_candidate_references(
            observed,
            tuple(review_references),
            include_exact_symbol_peers=True,
        )
    )
    all_references = candidates | review_references
    entries: list[ConnectorCoverageEntry] = []
    bound_interfaces: set[str] = set()

    for reference in sorted(all_references):
        review = review_by_reference.get(reference)
        if reference.casefold() in duplicate_reviews:
            entries.append(duplicate_connector_review_entry(reference))
            continue
        if reference not in observed.component_symbols and reference not in observed.components:
            entries.append(
                unavailable_connector_entry(
                    reference,
                    review,
                    "STALE",
                    "Reviewed reference is not present in the exported symbol inventory",
                )
            )
            continue
        if reference not in observed.component_symbols:
            entries.append(
                unavailable_connector_entry(
                    reference,
                    review,
                    "INCOMPLETE",
                    "Exported component has no symbol definition for pin inventory",
                )
            )
            continue
        if review is None:
            entries.append(undeclared_connector_entry(observed, reference, nets_by_pin))
            continue
        if review.disposition == "not_applicable":
            entries.append(
                ConnectorCoverageEntry(
                    reference=reference,
                    status="NOT_APPLICABLE",
                    basis=review.basis,
                )
            )
            continue

        interface_id = review.interface_id
        assert interface_id is not None
        bound_interfaces.add(interface_id)
        issues: list[str] = []
        if inventory_review is not None and inventory_review.require_complete_native_symbols:
            issues.extend(connector_inventory_state_issues(observed, reference))
        issues.extend(
            native_identity.issues(
                observed, reference, set(review.pin_map.values()) | set(review.unlisted_pin_reasons)
            )
        )
        interface = None if interfaces is None else interfaces.get(interface_id)
        interface_pins: dict[str, InterfacePin] = {}
        if interface is None:
            issues.append(f"Interface catalog has no record for {interface_id}")
            interface_pin_numbers: set[str] = set()
        else:
            interface_pins = {pin.number: pin for pin in interface.pins}
            interface_pin_numbers = set(interface_pins)
        mapped_interface_pins = set(review.pin_map)
        interface_pins_unmapped = tuple(sorted(interface_pin_numbers - mapped_interface_pins))
        unknown_interface_pins = tuple(sorted(mapped_interface_pins - interface_pin_numbers))
        if interface_pins_unmapped:
            issues.append("One or more catalogued interface pins have no component pin mapping")
        if unknown_interface_pins:
            issues.append(
                "Pin map includes numbers absent from the selected interface catalog record"
            )
        issues.extend(
            reviewed_connector_identity_issues(
                observed,
                reference,
                symbol=review.expected_symbol,
                footprint=review.expected_footprint,
                part_id=review.expected_part_id,
            )
        )
        issues.extend(
            reviewed_pin_metadata_issues(
                observed,
                reference,
                review.expected_pin_functions,
                review.expected_pin_electrical_types,
            )
        )
        if review.require_mapped_roles:
            unclassified = unclassified_mapped_roles(mapped_interface_pins, interface_pins)
            if unclassified:
                issues.append(f"Mapped interface pins require explicit roles: {unclassified}")
        mapped_pins = tuple(
            ConnectorMappedPinEvidence(
                interface_pin_number=interface_pin_number,
                interface_signal=interface_pins[interface_pin_number].signal,
                component_pin=f"{reference}.{component_pin_number}",
                role=interface_pins[interface_pin_number].role,
                voltage_domain=interface_pins[interface_pin_number].voltage_domain,
                symbol_function=observed.pin_functions.get(f"{reference}.{component_pin_number}"),
                electrical_type=observed.pin_electrical_types.get(
                    f"{reference}.{component_pin_number}"
                ),
                unconnected_reason=review.unconnected_pin_reasons.get(component_pin_number),
                nets=tuple(sorted(nets_by_pin.get(f"{reference}.{component_pin_number}", ()))),
            )
            for interface_pin_number, component_pin_number in sorted(review.pin_map.items())
            if interface_pin_number in interface_pins
        )
        if review.require_connected_mapped_contacts:
            issues.extend(reviewed_contact_assignment_issues(mapped_pins, observed, reference))
        issues.extend(
            reviewed_power_contact_issues(
                review, mapped_pins, observed, connector_references=tuple(review_references)
            )
        )
        known_component_pins = observed.component_pin_numbers.get(reference)
        if known_component_pins is None:
            component_pins: set[str] = set()
            issues.append("Native netlist has no complete pin-number inventory for this reference")
            component_pins_unaccounted: tuple[str, ...] = ()
            component_pins_unknown = tuple(
                sorted(set(review.pin_map.values()) | set(review.unlisted_pin_reasons))
            )
        else:
            component_pins = set(known_component_pins)
            accounted = set(review.pin_map.values()) | set(review.unlisted_pin_reasons)
            component_pins_unaccounted = tuple(sorted(component_pins - accounted))
            component_pins_unknown = tuple(sorted(accounted - component_pins))
            if component_pins_unaccounted:
                issues.append("One or more exported component pins have no review disposition")
            if component_pins_unknown:
                issues.append("Review names component pins absent from the exported symbol")

        unreviewed_component_pin_evidence = collect_unreviewed_connector_pins(
            observed,
            reference,
            component_pins_unaccounted,
            nets_by_pin,
        )

        reasoned_open_assignments = tuple(
            sorted(
                component_pin_number
                for component_pin_number in review.unconnected_pin_reasons
                if nets_by_pin.get(f"{reference}.{component_pin_number}")
            )
        )
        if reasoned_open_assignments:
            issues.append(
                "Pins with intentional no-connect reasons have net assignments: "
                f"{reasoned_open_assignments}"
            )
        contradictory_pins = tuple(
            sorted(
                number
                for number in set(review.pin_map.values()) | set(review.unlisted_pin_reasons)
                if f"{reference}.{number}".casefold() in contradictory
            )
        )
        if contradictory_pins:
            issues.append(
                f"Native pins are both assigned and explicitly unconnected: {contradictory_pins}"
            )
        ambiguous_pins = tuple(
            sorted(
                number
                for number in set(review.pin_map.values()) | set(review.unlisted_pin_reasons)
                if f"{reference}.{number}".casefold() in ambiguous
            )
        )
        if ambiguous_pins:
            issues.append(f"Native pins have multiple net assignments: {ambiguous_pins}")
        if review.return_comparison_group is not None and not any(
            pin.role == "return" for pin in mapped_pins
        ):
            issues.append(
                "Return-comparison group is declared but the interface map has no return-role pin"
            )
        if review.supply_comparison_group is not None and not any(
            pin.role == "supply" and pin.voltage_domain is not None for pin in mapped_pins
        ):
            issues.append(
                "Supply-comparison group is declared but the interface map has no "
                "voltage-domain supply-role pin"
            )

        entries.append(
            ConnectorCoverageEntry(
                reference=reference,
                status="INCOMPLETE" if issues else "COVERED",
                native_symbol=observed.component_symbols[reference],
                native_footprint=(
                    (observed.components[reference].footprint or None)
                    if reference in observed.components
                    else None
                ),
                native_part_id=(
                    observed.components[reference].part_id
                    if reference in observed.components
                    else None
                ),
                expected_symbol=review.expected_symbol,
                expected_footprint=review.expected_footprint,
                expected_part_id=review.expected_part_id,
                expected_pin_functions=review.expected_pin_functions,
                expected_pin_electrical_types=review.expected_pin_electrical_types,
                interface_id=interface_id,
                basis=review.basis,
                peer_assignment_group=review.peer_assignment_group,
                peer_assignment_basis=review.peer_assignment_basis,
                return_comparison_group=review.return_comparison_group,
                return_comparison_basis=review.return_comparison_basis,
                supply_comparison_group=review.supply_comparison_group,
                supply_comparison_basis=review.supply_comparison_basis,
                **common_power_policy(review),
                required_power_peer_components=review.required_power_peer_components,
                required_power_peer_pins=review.required_power_peer_pins,
                require_all_power_peer_pins=review.require_all_power_peer_pins,
                require_named_power_peer_roles=review.require_named_power_peer_roles,
                require_connected_mapped_contacts=review.require_connected_mapped_contacts,
                interface_pin_map=dict(sorted(review.pin_map.items())),
                unlisted_pin_reasons=dict(sorted(review.unlisted_pin_reasons.items())),
                mapped_pins=mapped_pins,
                unreviewed_component_pin_evidence=unreviewed_component_pin_evidence,
                interface_pins_unmapped=interface_pins_unmapped,
                interface_pins_unknown=unknown_interface_pins,
                component_pins_unaccounted=component_pins_unaccounted,
                component_pins_unknown=component_pins_unknown,
                issues=tuple(issues),
            )
        )

    entries = list(check_power_domain_groups(tuple(entries), reviews))
    unbound_interfaces = tuple(sorted(set(project_interfaces) - bound_interfaces))
    if not candidates and not reviews and not project_interfaces and not catalog_issues:
        coverage_status: Literal[
            "COMPLETE", "INCOMPLETE", "UNDECLARED", "UNASSESSED", "SCOPE_UNREVIEWED"
        ] = "UNASSESSED" if inventory_review is None else "COMPLETE"
    elif catalog_issues or any(item.status in {"INCOMPLETE", "STALE"} for item in entries):
        coverage_status = "INCOMPLETE"
    elif any(item.status == "UNDECLARED" for item in entries) or unbound_interfaces:
        coverage_status = "UNDECLARED"
    elif inventory_review is None:
        coverage_status = "SCOPE_UNREVIEWED"
    else:
        coverage_status = "COMPLETE"

    return ConnectorCoverageReport(
        status=coverage_status,
        scope=_SCOPE,
        project_interfaces=tuple(sorted(project_interfaces)),
        unbound_interface_ids=unbound_interfaces,
        inventory_review_basis=None if inventory_review is None else inventory_review.basis,
        require_complete_native_symbols=(
            inventory_review is not None and inventory_review.require_complete_native_symbols
        ),
        interface_catalog_path=interface_catalog_path,
        interface_catalog_sha256=interface_catalog_sha256,
        entries=tuple(entries),
        catalog_issues=catalog_issues,
    )


def source_matched_connector_pin_evidence(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> ConnectorMappedPinEvidenceByComponentPin:
    """Return complete interface mappings only when their evidence matches this netlist."""
    if coverage is None or coverage.interface_catalog_sha256 is None:
        return MappingProxyType({})

    nets_by_pin: dict[str, set[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            nets_by_pin.setdefault(pin, set()).add(net)
    contradictory = contradictory_native_pins(observed)
    ambiguous = ambiguous_native_pins(observed)

    identity = connector_native_identity(observed)

    result: dict[Reference, ConnectorMappedPinEvidence] = {}
    for entry in unique_covered_connector_entries(coverage):
        if coverage.require_complete_native_symbols and connector_inventory_state_issues(
            observed, entry.reference
        ):
            continue
        if not identity.matches(observed, entry.reference, entry.native_symbol):
            continue
        if identity.issues(
            observed,
            entry.reference,
            set(entry.interface_pin_map.values()) | set(entry.unlisted_pin_reasons),
        ):
            continue
        if reviewed_connector_identity_issues(
            observed,
            entry.reference,
            symbol=entry.expected_symbol,
            footprint=entry.expected_footprint,
            part_id=entry.expected_part_id,
        ):
            continue
        if reviewed_pin_metadata_issues(
            observed,
            entry.reference,
            entry.expected_pin_functions,
            entry.expected_pin_electrical_types,
        ):
            continue
        component_pin_numbers = observed.component_pin_numbers.get(entry.reference)
        if component_pin_numbers is None or len(component_pin_numbers) != len(
            set(component_pin_numbers)
        ):
            continue
        component_pin_set = set(component_pin_numbers)
        mapped_component_pins = tuple(entry.interface_pin_map.values())
        if len(mapped_component_pins) != len(set(mapped_component_pins)) or set(
            mapped_component_pins
        ) & set(entry.unlisted_pin_reasons):
            continue

        accounted_pins = set(mapped_component_pins) | set(entry.unlisted_pin_reasons)
        if component_pin_set != accounted_pins:
            continue
        if any(
            f"{entry.reference}.{number}".casefold() in contradictory | ambiguous
            for number in accounted_pins
        ):
            continue
        if len(entry.mapped_pins) != len(entry.interface_pin_map) or {
            item.interface_pin_number for item in entry.mapped_pins
        } != set(entry.interface_pin_map):
            continue

        source_matches = True
        for item in entry.mapped_pins:
            component_reference, separator, component_pin_number = item.component_pin.rpartition(
                "."
            )
            if (
                not separator
                or item.component_pin.casefold() in identity.ambiguous_pins
                or component_reference != entry.reference
                or entry.interface_pin_map.get(item.interface_pin_number) != component_pin_number
                or component_pin_number not in component_pin_set
                or observed.pin_functions.get(item.component_pin) != item.symbol_function
                or observed.pin_electrical_types.get(item.component_pin) != item.electrical_type
                or tuple(sorted(nets_by_pin.get(item.component_pin, ()))) != item.nets
            ):
                source_matches = False
                break
        if entry.require_connected_mapped_contacts and reviewed_contact_assignment_issues(
            entry.mapped_pins, observed, entry.reference
        ):
            continue
        if not source_matches or reviewed_power_contact_issues(
            entry,
            entry.mapped_pins,
            observed,
            connector_references=tuple(member.reference for member in coverage.entries),
        ):
            continue
        result.update({item.component_pin: item for item in entry.mapped_pins})
    return current_power_group_evidence(coverage, result)


def source_matched_connector_peer_assignment_groups(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> ConnectorComparisonScopes:
    """Return reviewed comparison scopes only when their connector maps still match."""
    if coverage is None:
        return MappingProxyType({})
    pin_evidence = source_matched_connector_pin_evidence(observed, coverage)
    result: dict[str, ConnectorComparisonScope] = {}
    for entry in coverage.entries:
        if (
            entry.status != "COVERED"
            or entry.interface_id is None
            or entry.peer_assignment_group is None
            or entry.peer_assignment_basis is None
            or not entry.mapped_pins
        ):
            continue
        if all(pin_evidence.get(pin.component_pin) == pin for pin in entry.mapped_pins):
            result[entry.reference] = ConnectorComparisonScope(
                group=entry.peer_assignment_group,
                basis=entry.peer_assignment_basis,
            )
    return MappingProxyType(result)


def source_matched_connector_return_comparison_groups(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> ConnectorComparisonScopes:
    """Return return-pin scopes only for complete maps that still match this netlist."""
    if coverage is None:
        return MappingProxyType({})
    pin_evidence = source_matched_connector_pin_evidence(observed, coverage)
    result: dict[str, ConnectorComparisonScope] = {}
    for entry in coverage.entries:
        if entry.return_comparison_group is None:
            continue
        if (
            entry.status != "COVERED"
            or entry.interface_id is None
            or entry.return_comparison_basis is None
            or not any(pin.role == "return" for pin in entry.mapped_pins)
            or not all(pin_evidence.get(pin.component_pin) == pin for pin in entry.mapped_pins)
        ):
            # A stale explicit scope must not partition the remaining current peers.
            return MappingProxyType({})
        result[entry.reference] = ConnectorComparisonScope(
            group=entry.return_comparison_group,
            basis=entry.return_comparison_basis,
        )
    return MappingProxyType(result)


def source_matched_connector_supply_comparison_groups(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> ConnectorComparisonScopes:
    """Return supply scopes only for complete maps that still match this netlist."""
    if coverage is None:
        return MappingProxyType({})
    pin_evidence = source_matched_connector_pin_evidence(observed, coverage)
    result: dict[str, ConnectorComparisonScope] = {}
    for entry in coverage.entries:
        if entry.supply_comparison_group is None:
            continue
        if (
            entry.status != "COVERED"
            or entry.interface_id is None
            or entry.supply_comparison_basis is None
            or not any(
                pin.role == "supply" and pin.voltage_domain is not None for pin in entry.mapped_pins
            )
            or not all(pin_evidence.get(pin.component_pin) == pin for pin in entry.mapped_pins)
        ):
            # A stale explicit scope must never partition the remaining current peers.
            return MappingProxyType({})
        result[entry.reference] = ConnectorComparisonScope(
            group=entry.supply_comparison_group,
            basis=entry.supply_comparison_basis,
        )
    return MappingProxyType(result)
