"""Replay netlist-backed return-domain findings from the shared source scan."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_component_candidates import component_candidates
from .design_lint_connector_candidates import connector_candidates
from .design_lint_types import Candidate
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan

RETURN_NETLIST_CANDIDATE_RULE_IDS = frozenset(
    {
        "component.repeated_return_pin_function",
        "component.unconnected_return_pin",
        "connector.no_connected_return",
        "connector.return_pin_on_positive_rail",
        "connector.unconnected_return_pin",
        "net.numbered_returns",
        "net.return_labels_without_pin_roles",
    }
)


def return_candidates_from_report_source(
    source_scan: NetlistCandidateReportSourceScan,
    connector_coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Rebuild netlist-backed return candidates through their owning theme services."""
    reviewed_references = (
        connector_coverage.reviewed_connector_references if connector_coverage is not None else ()
    )
    observed = source_scan.observed_netlist
    candidates = (
        *component_candidates(observed, reviewed_connector_references=reviewed_references),
        *connector_candidates(
            observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_references,
            netlist_sha256=source_scan.netlist_sha256,
        ),
    )
    return tuple(
        sorted(
            (
                candidate
                for candidate in candidates
                if candidate.rule_id in RETURN_NETLIST_CANDIDATE_RULE_IDS
            ),
            key=lambda candidate: (
                candidate.rule_id,
                candidate.subject.casefold(),
                candidate.subject,
            ),
        )
    )
