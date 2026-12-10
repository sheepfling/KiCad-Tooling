"""Replay source-bound netlist candidate evidence in a validated lint report."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_open_output_bias_validation import (
    OpenOutputBiasReportValidationInput,
    validate_open_output_bias_report_sources,
)
from .design_lint_report_pcb_drc_global_severity_validation import (
    validate_pcb_drc_global_severity_report_sources,
)
from .design_lint_report_pcb_dru_rule_source_validation import (
    validate_pcb_dru_rule_report_sources,
)
from .design_lint_report_pcb_thermal_pad_scope_validation import (
    validate_pcb_thermal_pad_scope_report_sources,
)
from .design_lint_report_protocol_candidate_validation import (
    validate_protocol_candidate_report_sources,
)
from .design_lint_report_return_domain_validation import (
    validate_return_domain_candidate_report_sources,
)
from .design_lint_report_status_validation import ReportSchemaVersion, ReportStatus
from .design_lint_report_usb_peer_group_validation import (
    UsbPeerGroupReportValidationInput,
    validate_usb_peer_group_report_sources,
)
from .model_primitives import Digest, RepositoryPath
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .pcb_thermal_pad_scope_report_source_models import PcbThermalPadScopeReportSourceScan
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


class ReportSourceReplayContext(Protocol):
    """Typed report evidence needed to replay saved netlist candidate findings."""

    findings: tuple[DesignLintFinding, ...]
    status: ReportStatus
    netlist_sha256: Digest | None
    project_manifest_sha256: Digest | None
    schema_version: ReportSchemaVersion
    connector_coverage: ConnectorCoverageReport | None
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None
    source_hashes: Mapping[RepositoryPath, Digest]
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    netlist_candidate_source_scan: NetlistCandidateReportSourceScan | None
    pcb_thermal_pad_scope_source_scan: PcbThermalPadScopeReportSourceScan | None
    pcb_thermal_via_coverage: PcbThermalViaCoverageReport


def validate_report_source_replay(report: ReportSourceReplayContext) -> None:
    """Run candidate replay checks in their established report-validation order."""
    findings_complete = report.status != "BLOCKED" or bool(report.findings)
    validate_protocol_candidate_report_sources(
        findings=report.findings,
        source_scan=report.netlist_candidate_source_scan,
        connector_coverage=report.connector_coverage,
        report_netlist_sha256=report.netlist_sha256,
        schema_version=report.schema_version,
        findings_complete=findings_complete,
    )
    validate_return_domain_candidate_report_sources(
        findings=report.findings,
        source_scan=report.netlist_candidate_source_scan,
        connector_coverage=report.connector_coverage,
        report_netlist_sha256=report.netlist_sha256,
        schema_version=report.schema_version,
        findings_complete=findings_complete,
    )
    validate_pcb_drc_global_severity_report_sources(
        findings=report.findings,
        source_scan=report.pcb_drc_global_severity_source_scan,
        source_hashes=report.source_hashes,
        report_status=report.status,
        schema_version=report.schema_version,
        findings_complete=findings_complete,
    )
    validate_pcb_dru_rule_report_sources(
        findings=report.findings,
        source_scan=report.pcb_dru_rule_report_source_scan,
        source_hashes=report.source_hashes,
        report_status=report.status,
        schema_version=report.schema_version,
        findings_complete=findings_complete,
    )
    validate_usb_peer_group_report_sources(
        UsbPeerGroupReportValidationInput(
            findings=report.findings,
            peer_coverage=report.usb_peer_reference_coverage,
            mapped_check_runs=report.mapped_check_runs,
            connector_coverage=report.connector_coverage,
            protocol_source_scan=report.netlist_candidate_source_scan,
            report_netlist_sha256=report.netlist_sha256,
            schema_version=report.schema_version,
            findings_complete=findings_complete,
        )
    )
    validate_open_output_bias_report_sources(
        OpenOutputBiasReportValidationInput(
            findings=report.findings,
            source_scan=report.netlist_candidate_source_scan,
            report_netlist_sha256=report.netlist_sha256,
            schema_version=report.schema_version,
            findings_complete=findings_complete,
        )
    )
    validate_pcb_thermal_pad_scope_report_sources(
        findings=report.findings,
        source_scan=report.pcb_thermal_pad_scope_source_scan,
        netlist_source_scan=report.netlist_candidate_source_scan,
        thermal_via_coverage=report.pcb_thermal_via_coverage,
        report_netlist_sha256=report.netlist_sha256,
        report_project_manifest_sha256=report.project_manifest_sha256,
        schema_version=report.schema_version,
        findings_complete=findings_complete,
    )
