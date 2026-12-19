"""Summarize connector candidates for coverage reporting."""

from .connector_coverage_models import ConnectorCoverageReport
from .connector_peer_pin_candidate_results import (
    ConnectorCandidateResult,
    ConnectorPeerPinFindingCounts,
)
from .connector_stateful_contact_models import ConnectorStatefulContactMap
from .netlist_contract_models import NetlistContract


def scan_connector_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    power_output_review_enabled: bool = True,
    stateful_contact_map: ConnectorStatefulContactMap | None = None,
    cross_voltage_enabled: bool = False,
    native_power_return_enabled: bool = False,
) -> ConnectorCandidateResult:
    """Return connector findings with the summary needed by peer-pin coverage."""
    from .design_lint_connector_candidates import connector_candidates

    found = connector_candidates(
        observed,
        connector_coverage=connector_coverage,
        reviewed_connector_references=reviewed_connector_references,
        power_output_review_enabled=power_output_review_enabled,
        stateful_contact_map=stateful_contact_map,
        cross_voltage_enabled=cross_voltage_enabled,
        native_power_return_enabled=native_power_return_enabled,
    )
    return ConnectorCandidateResult(
        candidates=found,
        peer_pin_finding_counts=ConnectorPeerPinFindingCounts.from_candidates(found),
    )
