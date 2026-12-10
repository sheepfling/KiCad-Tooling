"""Reconcile persisted control-input sources with report findings and coverage."""

from __future__ import annotations

from dataclasses import dataclass

from .control_candidate_report_source_models import ControlCandidateReportSourceScan
from .control_candidate_report_source_projection import (
    CONTROL_CANDIDATE_RULE_IDS,
    CONTROL_INPUT_CANDIDATE_RULE_IDS,
    control_candidates_from_report_source_scan,
)
from .control_input_models import ControlInputBiasHeuristicCoverage
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class ControlCandidateReportValidationInput:
    """Retained candidates plus their report-level identity and coverage context."""

    findings: tuple[DesignLintFinding, ...]
    source_scan: ControlCandidateReportSourceScan | None
    coverage: ControlInputBiasHeuristicCoverage
    report_netlist_sha256: Digest | None
    require_source_scan: bool
    findings_complete: bool
    schema_version: ReportSchemaVersion = "58"


def validate_control_candidate_report_sources(
    inputs: ControlCandidateReportValidationInput,
) -> None:
    """Bind the retained control source rows to report identity and findings."""
    source_rule_ids = (
        CONTROL_INPUT_CANDIDATE_RULE_IDS
        if report_schema_is_at_least(inputs.schema_version, 58)
        else CONTROL_CANDIDATE_RULE_IDS
    )
    source_scan = inputs.source_scan
    if source_scan is None:
        has_control_findings = any(
            finding.rule_id in source_rule_ids for finding in inputs.findings
        )
        if (
            inputs.require_source_scan
            and inputs.findings_complete
            and (has_control_findings or inputs.coverage.entries)
        ):
            raise ValueError("Design-lint schema v36 requires control candidate source rows")
        return

    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("Control candidate scan must match the report netlist")
    if (
        source_scan.contract_source_path != inputs.coverage.source_path
        or source_scan.contract_source_sha256 != inputs.coverage.source_sha256
    ):
        raise ValueError("Control candidate scan must match retained contract source identity")
    if not inputs.findings_complete:
        return

    validate_report_candidate_projection(
        inputs.findings,
        control_candidates_from_report_source_scan(source_scan),
        source_rule_ids,
        "Control findings must match retained typed source rows",
    )
