"""Validate retained source replay for netlist-backed return-domain findings."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .design_lint_return_report_sources import (
    RETURN_NETLIST_CANDIDATE_RULE_IDS,
    return_candidates_from_report_source,
)
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan

_SOURCE_SCHEMA_VERSION = 59
_RULE_IDS = frozenset(RETURN_NETLIST_CANDIDATE_RULE_IDS)
_MISMATCH = "Return findings must match retained source inputs"


def validate_return_domain_candidate_report_sources(
    *,
    findings: tuple[DesignLintFinding, ...],
    source_scan: NetlistCandidateReportSourceScan | None,
    connector_coverage: ConnectorCoverageReport | None,
    report_netlist_sha256: Digest | None,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Bind schema-59 return findings to the native netlist and connector map."""
    if not report_schema_is_at_least(schema_version, _SOURCE_SCHEMA_VERSION):
        return

    rule_findings = tuple(finding for finding in findings if finding.rule_id in _RULE_IDS)
    require_source_scan = findings_complete and report_netlist_sha256 is not None
    if source_scan is None:
        if require_source_scan or rule_findings:
            raise ValueError("Design-lint schema v59 requires return-domain candidate source rows")
        return

    if source_scan.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Return-domain source rows must match this report's netlist")
    if (
        connector_coverage is not None
        and connector_coverage.status != "BLOCKED"
        and connector_coverage.netlist_sha256 != report_netlist_sha256
    ):
        raise ValueError("Return-domain connector coverage must match this report's netlist")

    if findings_complete:
        validate_report_candidate_projection(
            findings,
            return_candidates_from_report_source(source_scan, connector_coverage),
            _RULE_IDS,
            _MISMATCH,
        )
