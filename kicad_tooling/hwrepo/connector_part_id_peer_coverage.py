"""Canonical PART_ID peer coverage summary for live and saved reports."""

from __future__ import annotations

from .connector_part_id_peer_models import ConnectorPartIdPeerPinCoverage
from .connector_part_id_peer_report_models import ConnectorPartIdPeerPinCandidateSource
from .connector_peer_pin_scan import ConnectorPartIdPeerPinScan
from .connector_pin_metadata import has_meaningful_pin_function
from .model_primitives import Digest


def build_connector_part_id_peer_pin_coverage(
    scan: ConnectorPartIdPeerPinScan,
    netlist_sha256: Digest,
    outlier_finding_count: int,
    divergence_finding_count: int,
    candidate_sources: tuple[ConnectorPartIdPeerPinCandidateSource, ...],
) -> ConnectorPartIdPeerPinCoverage:
    """Summarize candidate outcomes and source facts using one shared report contract."""
    unknown_function_count = 0
    meaningful_function_count = 0
    ambiguous_assignment_count = 0
    common_assignment_count = 0
    different_assignment_count = 0
    all_unassigned_count = 0
    open_assignment_count = 0
    for group in scan.pin_groups:
        if has_meaningful_pin_function(group.pin_function):
            meaningful_function_count += 1
        else:
            unknown_function_count += 1
        assignments = tuple(group.assignments.values())
        if any(len(nets) > 1 for nets in assignments):
            ambiguous_assignment_count += 1
            continue
        if any(not nets for nets in assignments):
            open_assignment_count += 1
        if all(not nets for nets in assignments):
            all_unassigned_count += 1
        elif len(set(assignments)) > 1:
            different_assignment_count += 1
        else:
            common_assignment_count += 1

    incomplete_evidence_count = (
        scan.incomplete_component_identity_group_count
        + scan.incomplete_pin_inventory_group_count
        + scan.incomplete_pin_metadata_group_count
    )
    status = (
        "NO_CANDIDATES"
        if scan.candidate_group_count == 0
        else "INCOMPLETE_EVIDENCE"
        if scan.eligible_peer_group_count == 0 and scan.differing_pin_metadata_group_count == 0
        else "PARTIALLY_EVALUATED"
        if scan.differing_pin_metadata_group_count > 0
        else "NO_COMPARABLE_PIN_GROUPS"
        if not scan.pin_groups
        else "PARTIALLY_EVALUATED"
        if incomplete_evidence_count > 0
        else "EVALUATED"
    )
    return ConnectorPartIdPeerPinCoverage(
        status=status,
        netlist_sha256=netlist_sha256,
        candidate_group_count=scan.candidate_group_count,
        incomplete_component_identity_group_count=(scan.incomplete_component_identity_group_count),
        incomplete_pin_inventory_group_count=scan.incomplete_pin_inventory_group_count,
        incomplete_pin_metadata_group_count=scan.incomplete_pin_metadata_group_count,
        differing_pin_metadata_group_count=scan.differing_pin_metadata_group_count,
        eligible_peer_group_count=scan.eligible_peer_group_count,
        incomplete_pin_inventory_references=scan.incomplete_pin_inventory_references,
        compared_pin_group_count=len(scan.pin_groups),
        unknown_function_pin_group_count=unknown_function_count,
        meaningful_function_pin_group_count=meaningful_function_count,
        ambiguous_assignment_pin_group_count=ambiguous_assignment_count,
        common_assignment_pin_group_count=common_assignment_count,
        different_assignment_pin_group_count=different_assignment_count,
        all_unassigned_pin_group_count=all_unassigned_count,
        open_assignment_pin_group_count=open_assignment_count,
        outlier_finding_count=outlier_finding_count,
        divergence_finding_count=divergence_finding_count,
        candidate_sources=candidate_sources,
    )
