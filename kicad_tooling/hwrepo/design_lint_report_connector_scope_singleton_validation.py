"""Validate saved connector scope singleton findings against retained native inputs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .connector_coverage_models import ConnectorCoverageReport
from .connector_scope_singleton_report_source_models import (
    ConnectorScopeSingletonReportSourceScan,
)
from .design_lint_connector_scope_candidate_evidence import RULE_ID
from .design_lint_connector_scope_singleton_report_sources import (
    connector_scope_singleton_candidates_from_report_source,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ConnectorScopeSingletonReportEvidence:
    """Connector coverage and retained netlist entering saved-report replay."""

    coverage: ConnectorCoverageReport | None
    source_scan: ConnectorScopeSingletonReportSourceScan | None


class _ReportSourceIdentity(Protocol):
    @property
    def netlist_sha256(self) -> Digest | None: ...


class _ReportFindingContext(Protocol):
    @property
    def findings(self) -> tuple[DesignLintFinding, ...]: ...

    @property
    def schema_version(self) -> ReportSchemaVersion: ...

    @property
    def complete(self) -> bool: ...


class _ConnectorScopeSingletonDispatchInput(Protocol):
    @property
    def connector_scope_singleton(self) -> ConnectorScopeSingletonReportEvidence | None: ...

    @property
    def source_identity(self) -> _ReportSourceIdentity: ...

    @property
    def finding_context(self) -> _ReportFindingContext: ...


def validate_connector_scope_singleton_report_evidence(
    evidence: ConnectorScopeSingletonReportEvidence,
    findings: tuple[DesignLintFinding, ...],
    report_netlist_sha256: Digest | None,
    *,
    schema_version: ReportSchemaVersion,
    findings_complete: bool,
) -> None:
    """Bind schema-56 sources and replay the complete live candidate projection."""
    rule_findings = tuple(finding for finding in findings if finding.rule_id == RULE_ID)
    source_scan = evidence.source_scan
    coverage = evidence.coverage
    require_source_scan = (
        report_schema_is_at_least(schema_version, 56) and findings_complete and coverage is not None
    )
    if source_scan is None:
        if report_schema_is_at_least(schema_version, 56) and (require_source_scan or rule_findings):
            raise ValueError("Design-lint schema v56 requires connector scope source rows")
        return

    if not report_schema_is_at_least(schema_version, 56):
        raise ValueError("Connector scope source rows require report schema version 56")
    if coverage is None:
        raise ValueError("Connector scope source rows require retained connector coverage")
    if source_scan.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Connector scope source rows must match this report's netlist")
    if coverage.status != "BLOCKED" and coverage.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Connector scope coverage must match this report's netlist")

    if findings_complete:
        validate_report_candidate_projection(
            findings,
            connector_scope_singleton_candidates_from_report_source(source_scan, coverage),
            {RULE_ID},
            "Connector scope singleton findings must match retained source inputs",
        )


def validate_connector_scope_singleton_report_evidence_if_present(
    inputs: _ConnectorScopeSingletonDispatchInput,
) -> None:
    """Dispatch this optional report route without growing the shared coordinator."""
    evidence = inputs.connector_scope_singleton
    if evidence is None:
        return
    context = inputs.finding_context
    validate_connector_scope_singleton_report_evidence(
        evidence,
        context.findings,
        inputs.source_identity.netlist_sha256,
        schema_version=context.schema_version,
        findings_complete=context.complete,
    )
