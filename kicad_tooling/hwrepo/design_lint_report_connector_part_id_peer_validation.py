"""Replay source-bound PART_ID connector coverage in saved reports."""

from __future__ import annotations

from .connector_part_id_peer_coverage import build_connector_part_id_peer_pin_coverage
from .connector_part_id_peer_models import ConnectorPartIdPeerPinCoverage
from .connector_part_id_peer_report_sources import (
    capture_connector_part_id_peer_candidate_sources,
    replay_connector_part_id_peer_scan,
)
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .design_lint_finding_models import DesignLintFinding
from .model_primitives import Digest


def validate_connector_part_id_peer_coverage_sources(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    netlist_sha256: Digest | None,
    findings: tuple[DesignLintFinding, ...],
    require_source_rows: bool,
) -> None:
    """Rebuild PART_ID coverage from retained native candidate facts."""
    if coverage is None:
        if require_source_rows and any(
            finding.rule_id
            in {
                "connector.peer_pin_assignment_outlier",
                "connector.peer_pin_assignment_divergence",
            }
            and finding.evidence.get("peer_identity_basis") == ("part_id",)
            for finding in findings
        ):
            raise ValueError("Schema-50 reports require connector peer-pin coverage")
        return

    part_id_coverage: ConnectorPartIdPeerPinCoverage = coverage.part_id_alias_coverage
    sources = part_id_coverage.candidate_sources
    if require_source_rows and sources is None:
        raise ValueError("Connector PART_ID coverage requires candidate source rows")
    if sources is None:
        return
    if len(sources) != part_id_coverage.candidate_group_count:
        raise ValueError("Connector PART_ID candidate sources must match candidate group count")
    source_references = tuple(
        member.reference.casefold() for source in sources for member in source.members
    )
    if len(set(source_references)) != len(source_references):
        raise ValueError("Connector PART_ID candidate references must be unique")
    part_ids = tuple(source.part_id.casefold() for source in sources)
    if len(set(part_ids)) != len(part_ids):
        raise ValueError("Connector PART_ID candidate identities must be unique")

    replayed_scan = replay_connector_part_id_peer_scan(sources)
    if capture_connector_part_id_peer_candidate_sources(replayed_scan.candidate_sources) != sources:
        raise ValueError("Connector PART_ID candidate rows must replay their selected source")
    if netlist_sha256 is None:
        raise ValueError("Connector PART_ID source replay requires the native netlist digest")

    outlier_finding_count = sum(
        finding.rule_id == "connector.peer_pin_assignment_outlier"
        and finding.evidence.get("peer_identity_basis") == ("part_id",)
        for finding in findings
    )
    divergence_finding_count = sum(
        finding.rule_id == "connector.peer_pin_assignment_divergence"
        and finding.evidence.get("peer_identity_basis") == ("part_id",)
        for finding in findings
    )
    expected = build_connector_part_id_peer_pin_coverage(
        replayed_scan,
        netlist_sha256,
        outlier_finding_count,
        divergence_finding_count,
        sources,
    )
    if part_id_coverage != expected:
        raise ValueError("Connector PART_ID coverage must match its candidate source rows")
