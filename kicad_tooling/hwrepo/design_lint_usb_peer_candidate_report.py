"""Rebuild USB peer-reference candidates from source rows in reports."""

from __future__ import annotations

from .design_lint_types import Candidate
from .design_lint_usb_peer_candidate_evidence import (
    project_usb_peer_reference_coverage_evidence,
    usb_peer_reference_candidate_presentation,
)
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


def usb_peer_reference_candidates_from_coverage(
    coverage: UsbPeerReferenceCoverageReport,
) -> tuple[Candidate, ...]:
    """Rebuild exact findings from retained supported paths and candidate supplements."""
    if coverage.path_entries is None or coverage.candidate_sources is None:
        return ()
    sources_by_identity = {item.path.identity: item for item in coverage.candidate_sources}
    candidates: list[Candidate] = []
    for path in coverage.path_entries:
        if path.reference_disposition != "SEPARATE_REFERENCE_REVIEW":
            continue
        identity = (
            path.connector_reference,
            path.phy_reference,
            path.connector_reference_net,
            path.phy_reference_net,
            path.data_path.connector_signal_family,
            path.data_path.phy_signal_family,
            path.data_path.port_group,
        )
        source = sources_by_identity.get(identity)
        if source is None:
            raise ValueError("USB candidate source must match a retained path")
        projection = project_usb_peer_reference_coverage_evidence(
            path,
            source,
            coverage.usb_data_path_map_sha256,
        )
        presentation = usb_peer_reference_candidate_presentation(
            connector_reference=path.connector_reference,
            phy_reference=path.phy_reference,
            connector_signal_family=path.data_path.connector_signal_family,
            port_group=path.data_path.port_group,
        )
        candidates.append(
            Candidate(
                rule_id=projection.rule_id,
                subject=presentation.subject,
                message=presentation.message,
                evidence=projection.evidence,
            )
        )
    return tuple(candidates)
