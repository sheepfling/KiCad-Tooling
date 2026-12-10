"""Validate retained I2C pull-up source rows against report facts and findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_i2c_pullup_report_source_projection import (
    I2C_PULLUP_CANDIDATE_RULE_IDS,
    i2c_pullup_candidates_from_report_source_scan,
)
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .i2c_pullup_report_source_models import I2cPullupCandidateReportSourceScan
from .model_primitives import Digest


@dataclass(frozen=True, slots=True)
class I2cPullupCandidateReportValidationInput:
    """Retained source rows plus the report's coverage and netlist identities."""

    findings: tuple[DesignLintFinding, ...]
    source_scan: I2cPullupCandidateReportSourceScan | None
    coverage: I2cPullupHeuristicCoverage
    report_netlist_sha256: Digest | None
    require_source_scan: bool
    findings_complete: bool


def validate_i2c_pullup_candidate_report_sources(
    inputs: I2cPullupCandidateReportValidationInput,
) -> None:
    """Bind source rows to coverage and reconstruct all complete I2C findings."""
    source_scan = inputs.source_scan
    if source_scan is None:
        has_i2c_pullup_findings = any(
            finding.rule_id in I2C_PULLUP_CANDIDATE_RULE_IDS for finding in inputs.findings
        )
        has_i2c_pullup_coverage = bool(inputs.coverage.entries or inputs.coverage.voltage_entries)
        if (
            inputs.require_source_scan
            and inputs.findings_complete
            and (has_i2c_pullup_findings or has_i2c_pullup_coverage)
        ):
            raise ValueError("Design-lint schema v35 requires I2C pull-up candidate source rows")
        return
    if source_scan.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("I2C pull-up candidate scan must match the report netlist")
    if (
        source_scan.contract_source_path != inputs.coverage.source_path
        or source_scan.contract_source_sha256 != inputs.coverage.source_sha256
    ):
        raise ValueError("I2C pull-up candidate scan must match retained contract source identity")
    if not inputs.findings_complete:
        return
    validate_report_candidate_projection(
        inputs.findings,
        i2c_pullup_candidates_from_report_source_scan(source_scan),
        I2C_PULLUP_CANDIDATE_RULE_IDS,
        "I2C pull-up findings must match retained typed source rows",
    )
