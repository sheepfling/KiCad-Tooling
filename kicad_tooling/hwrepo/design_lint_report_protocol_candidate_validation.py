"""Validate retained source replay for saved I3C, Ethernet, and USB findings."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_finding_models import DesignLintFinding
from .design_lint_protocol_report_sources import (
    I3C_CANDIDATE_RULE_IDS,
    PROTOCOL_CANDIDATE_RULE_IDS,
    i3c_candidates_from_report_source,
    protocol_candidates_from_report_source,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan


def validate_protocol_candidate_report_sources(
    *,
    findings: tuple[DesignLintFinding, ...],
    source_scan: NetlistCandidateReportSourceScan | None,
    connector_coverage: ConnectorCoverageReport | None,
    report_netlist_sha256: Digest | None,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Preserve schema-57 I3C reads and bind schema-58 I3C/Ethernet replay."""
    source_schema_version = 58 if report_schema_is_at_least(schema_version, 58) else 57
    source_rule_ids = (
        PROTOCOL_CANDIDATE_RULE_IDS if source_schema_version == 58 else I3C_CANDIDATE_RULE_IDS
    )
    rule_findings = tuple(finding for finding in findings if finding.rule_id in source_rule_ids)
    require_source_scan = (
        report_schema_is_at_least(schema_version, source_schema_version)
        and findings_complete
        and report_netlist_sha256 is not None
    )
    if source_scan is None:
        if report_schema_is_at_least(schema_version, source_schema_version) and (
            require_source_scan or rule_findings
        ):
            detail = "protocol" if source_schema_version == 58 else "I3C"
            raise ValueError(
                f"Design-lint schema v{source_schema_version} requires {detail} candidate source rows"
            )
        return

    if not report_schema_is_at_least(schema_version, source_schema_version):
        raise ValueError(
            f"Candidate source rows require report schema version {source_schema_version}"
        )
    if source_scan.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Protocol candidate source rows must match this report's netlist")
    if (
        connector_coverage is not None
        and connector_coverage.status != "BLOCKED"
        and connector_coverage.netlist_sha256 != report_netlist_sha256
    ):
        raise ValueError("Protocol connector coverage must match this report's netlist")

    if findings_complete:
        expected_candidates = (
            protocol_candidates_from_report_source(source_scan, connector_coverage)
            if source_schema_version == 58
            else i3c_candidates_from_report_source(source_scan, connector_coverage)
        )
        route_name = "Protocol" if source_schema_version == 58 else "I3C"
        validate_report_candidate_projection(
            findings,
            expected_candidates,
            source_rule_ids,
            f"{route_name} findings must match retained source inputs",
        )
