"""Select current fitted connector contacts with one mapped role and native net."""

from __future__ import annotations

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import partition_peer_assignments
from .connector_peer_pin_models import ConnectorPinRole
from .netlist_contract_models import NetlistContract


def source_matched_role_contacts(
    observed: NetlistContract, coverage: ConnectorCoverageReport, role: ConnectorPinRole
) -> tuple[ConnectorMappedPinEvidence, ...]:
    """Select assigned contacts only from complete, current interface evidence."""
    if coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {reference.casefold() for reference in observed.dnp_components}
    return tuple(
        item
        for pin, item in sorted(source_matched_connector_pin_evidence(observed, coverage).items())
        if pin.rpartition(".")[0].casefold() not in dnp
        and item.role == role
        and item.voltage_domain
        and item.unconnected_reason is None
        and (item.electrical_type or "").casefold() != "no_connect"
        and len(item.nets) == 1
    )


def contacts_share_comparison_scope(
    selected: tuple[ConnectorMappedPinEvidence, ...],
    population: tuple[ConnectorMappedPinEvidence, ...],
    scopes: ConnectorComparisonScopes,
) -> bool:
    """Partition the full domain population before checking selected contacts."""
    if not selected:
        return False
    domain = selected[0].voltage_domain
    assignments = {
        item.component_pin: item.nets for item in population if item.voltage_domain == domain
    }
    pins = {item.component_pin for item in selected}
    return any(
        pins <= set(partition.assignments_by_pin)
        for partition in partition_peer_assignments(assignments, scopes)
    )
