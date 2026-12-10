"""Capture and replay the connector comparison-scope singleton source route."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_scope_coverage_candidates import connector_scope_singleton_candidates
from .connector_scope_singleton_report_source_models import (
    ConnectorScopeSingletonReportSourceScan,
)
from .design_lint_finding_identity import candidate_fingerprint
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


def capture_connector_scope_singleton_report_source_scan(
    candidates: tuple[Candidate, ...],
    observed_netlist: NetlistContract | None,
    connector_coverage: ConnectorCoverageReport | None,
    netlist_sha256: Digest | None,
) -> ConnectorScopeSingletonReportSourceScan | None:
    """Retain the source input only when connector coverage entered this evaluation."""
    if observed_netlist is None or connector_coverage is None:
        return None

    expected = connector_scope_singleton_candidates(observed_netlist, connector_coverage)
    actual = tuple(
        item for item in candidates if item.rule_id == "connector.return_supply_scope_singleton"
    )
    if tuple(map(candidate_fingerprint, actual)) != tuple(map(candidate_fingerprint, expected)):
        raise ValueError("Connector scope source scan must match the live candidate owner")

    return ConnectorScopeSingletonReportSourceScan(
        netlist_sha256=netlist_sha256,
        observed_netlist=observed_netlist,
    )


def connector_scope_singleton_candidates_from_report_source(
    source_scan: ConnectorScopeSingletonReportSourceScan,
    connector_coverage: ConnectorCoverageReport,
) -> tuple[Candidate, ...]:
    """Replay through the same connector scope candidate service used during evaluation."""
    return connector_scope_singleton_candidates(
        source_scan.observed_netlist,
        connector_coverage,
    )
