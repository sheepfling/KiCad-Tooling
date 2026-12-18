"""Replay reviewed connector pin evidence against the current native netlist."""

from types import MappingProxyType

from .connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
    ConnectorMappedPinEvidenceByComponentPin,
)
from .connector_inventory_states import connector_inventory_state_issues
from .connector_native_identity import connector_native_identity
from .connector_power_group_separation import current_power_group_evidence
from .connector_power_role_connectivity import reviewed_power_contact_issues
from .connector_review_identity import unique_covered_connector_entries
from .connector_reviewed_connectivity import reviewed_contact_assignment_issues
from .connector_reviewed_identity import reviewed_connector_identity_issues
from .connector_reviewed_pin_metadata import reviewed_pin_metadata_issues
from .model_primitives import Reference
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pins,
    contradictory_native_pins,
    netlist_pin_net_assignments,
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
    occurrences = netlist_pin_net_assignments(observed)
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
                or len(occurrences.get(item.component_pin.casefold(), ())) > 1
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
