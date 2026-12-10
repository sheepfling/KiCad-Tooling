"""Replay open-output bias findings from the retained normalized netlist."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_open_output_bias_candidates import (
    OpenOutputBiasCandidateInputs,
    scan_open_output_bias_candidates,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan

OPEN_OUTPUT_BIAS_RULE_IDS = frozenset(
    {
        "signal.open_collector_input_without_visible_bias",
        "signal.open_emitter_input_without_visible_bias",
    }
)


@dataclass(frozen=True, slots=True)
class OpenOutputBiasReportValidationInput:
    """Open-output rule findings and their retained netlist source identity."""

    findings: tuple[DesignLintFinding, ...]
    source_scan: NetlistCandidateReportSourceScan | None
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_open_output_bias_report_sources(
    inputs: OpenOutputBiasReportValidationInput,
) -> None:
    """Recompute open-output candidates through the canonical capability owner."""
    if not report_schema_is_at_least(inputs.schema_version, 58):
        return

    rule_findings = tuple(
        finding for finding in inputs.findings if finding.rule_id in OPEN_OUTPUT_BIAS_RULE_IDS
    )
    source_scan = inputs.source_scan
    require_source_scan = inputs.findings_complete and (
        inputs.report_netlist_sha256 is not None or bool(rule_findings)
    )
    if source_scan is None:
        if require_source_scan or rule_findings:
            raise ValueError(
                "Design-lint schema v58 requires retained netlist source for open-output replay"
            )
        return
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("Open-output candidate source must match this report's netlist")
    if not inputs.findings_complete:
        return

    expected = scan_open_output_bias_candidates(
        OpenOutputBiasCandidateInputs(
            observed=source_scan.observed_netlist,
            netlist_sha256=source_scan.netlist_sha256,
        )
    )
    validate_report_candidate_projection(
        inputs.findings,
        expected,
        OPEN_OUTPUT_BIAS_RULE_IDS,
        "Open-output findings must match retained netlist replay",
    )
