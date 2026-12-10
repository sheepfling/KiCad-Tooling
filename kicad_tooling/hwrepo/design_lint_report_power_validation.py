"""Coordinate typed source replay for the power-owned design-lint rules."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_oscillator_output_path_validation import (
    OscillatorOutputPathReportValidationInput,
    validate_oscillator_output_path_report_sources,
)
from .design_lint_report_power_path_validation import (
    PowerPathReportValidationInput,
    validate_power_path_report_sources,
)
from .design_lint_report_power_sequence_validation import (
    PowerSequenceReportValidationInput,
    validate_power_sequence_report_sources,
)
from .design_lint_report_regulator_validation import validate_regulator_feedback_findings
from .design_lint_report_status_validation import (
    ReportSchemaVersion,
    report_schema_is_at_least,
)
from .model_primitives import Digest
from .oscillator_output_path_report_source_models import (
    OscillatorOutputPathCandidateReportSourceScan,
)
from .power_path_report_source_models import PowerPathCandidateReportSourceScan
from .power_sequence_report_source_models import PowerSequenceCandidateReportSourceScan
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .same_voltage_power_input_report_models import SameVoltagePowerInputSplitSource


@dataclass(frozen=True, slots=True)
class PowerReportValidationInput:
    """Power-owned source routes sharing the report's finding and identity context."""

    findings: tuple[DesignLintFinding, ...]
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool
    same_voltage_source_rows: tuple[SameVoltagePowerInputSplitSource, ...] | None
    regulator_feedback: RegulatorFeedbackCoverageReport
    power_path_source_scan: PowerPathCandidateReportSourceScan | None
    power_sequence_source_scan: PowerSequenceCandidateReportSourceScan | None
    oscillator_source_scan: OscillatorOutputPathCandidateReportSourceScan | None


def validate_power_report_sources(inputs: PowerReportValidationInput) -> None:
    """Dispatch independent power-rule evidence to each rule-family owner."""
    validate_regulator_feedback_findings(
        inputs.regulator_feedback,
        inputs.findings,
        complete=inputs.findings_complete,
        require_candidate_projection=report_schema_is_at_least(inputs.schema_version, 41),
    )
    validate_power_path_report_sources(
        PowerPathReportValidationInput(
            findings=inputs.findings,
            mapped_path_source_scan=inputs.power_path_source_scan,
            same_voltage_source_rows=inputs.same_voltage_source_rows,
            mapped_check_runs=inputs.mapped_check_runs,
            report_netlist_sha256=inputs.report_netlist_sha256,
            schema_version=inputs.schema_version,
            findings_complete=inputs.findings_complete,
        )
    )
    validate_power_sequence_report_sources(
        PowerSequenceReportValidationInput(
            findings=inputs.findings,
            source_scan=inputs.power_sequence_source_scan,
            mapped_check_runs=inputs.mapped_check_runs,
            report_netlist_sha256=inputs.report_netlist_sha256,
            schema_version=inputs.schema_version,
            findings_complete=inputs.findings_complete,
        )
    )
    validate_oscillator_output_path_report_sources(
        OscillatorOutputPathReportValidationInput(
            findings=inputs.findings,
            source_scan=inputs.oscillator_source_scan,
            mapped_check_runs=inputs.mapped_check_runs,
            report_netlist_sha256=inputs.report_netlist_sha256,
            schema_version=inputs.schema_version,
            findings_complete=inputs.findings_complete,
        )
    )
